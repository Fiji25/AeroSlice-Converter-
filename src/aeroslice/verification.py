"""Bambu project validation. Only model extrusion counts as evidence.

Coverage is a finite boundary sample check, not an equivalence or print proof.
Temporary projects never include geometry or per-object overrides from the template.
"""
from __future__ import annotations
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict
import numpy as np
import trimesh
from .core import Context, GeometryError, Model, Part, sha256
from .fileio import export_model, load_model, CORE
from .platform_support import resolve_slicer_executable, external_launch_environment


def validate_config(config):
    if not config or not config.get('template') or not config.get('executable'):
        raise GeometryError('请先选择拓竹程序和已保存的完整拓竹 3MF 项目，或明确关闭导出前刀路验证。')
    exe = resolve_slicer_executable(config['executable'])
    template = Path(config['template']).resolve()
    if not exe.is_file() or template.suffix.lower() != '.3mf' or not template.is_file():
        raise GeometryError('切片器程序或拓竹项目模板不存在。')
    try:
        with zipfile.ZipFile(template) as archive:
            info = archive.getinfo('Metadata/project_settings.config')
            if info.file_size > 8_000_000:
                raise GeometryError('拓竹项目配置过大')
            settings = json.loads(archive.read(info))
            with archive.open('3D/3dmodel.model') as stream:
                for event, element in ET.iterparse(stream, events=('end',)):
                    if element.tag == f'{{{CORE}}}metadata' and element.get('name')=='Application':
                        settings['_template_application'] = element.text or ''
                        break
    except (KeyError,zipfile.BadZipFile,ValueError) as error:
        raise GeometryError('需要完整拓竹项目模板，纯几何或损坏的 3MF 不含打印配置。') from error
    if not settings.get('printer_model') or not settings.get('printer_settings_id'):
        raise GeometryError('需要包含打印机、工艺和耗材的完整拓竹项目，不能使用纯几何 3MF。')
    if not settings.get('_template_application','').startswith('BambuStudio-'):
        raise GeometryError('请在拓竹中另存完整项目后再作为模板；需要原生拓竹项目标识。')
    if not settings.get('nozzle_diameter'):
        raise GeometryError('模板没有喷嘴配置。')
    for key in ('layer_height', 'initial_layer_print_height'):
        value = float(settings.get(key, 0))
        if not math.isfinite(value) or not .05 <= value <= .4:
            raise GeometryError('模板层高和首层高度必须为 0.05–0.40 mm')
    if str(settings.get('spiral_mode', '0')) != '0':
        raise GeometryError('刀路验证不支持螺旋花瓶模式，请在模板中关闭。')
    return exe, template, settings


def make_project(model_path, project_path, settings, mode, layer_bound=None, ctx=None, editable=None):
    """Use serialized output geometry, a fresh object, and one build instance."""
    ctx = ctx or Context()
    model = load_model(model_path, ctx, max_faces=3_000_000, split=False)
    mesh = model.mesh
    area = np.array([[float(v) for v in p.split('x')] for p in settings['printable_area']])
    if not np.isfinite(area).all() or area.shape[1] != 2:
        raise GeometryError('无法读取模板打印区域')
    from shapely.geometry import Polygon, box
    bounds = mesh.bounds
    offset = np.r_[(area.min(0) + area.max(0))/2 - bounds[:, :2].mean(0), -bounds[0, 2]]
    mesh.apply_translation(offset)
    b = mesh.bounds
    if not Polygon(area).covers(box(*b[0,:2], *b[1,:2])) or b[1,2] > float(settings['printable_height']) + .001:
        raise GeometryError('模型超出模板打印范围；不会缩放或旋转原模型，请更换模板或拆件。')
    # The original output coordinates stay intact. Placement applies to this test only.
    local = mesh.copy()
    position = mesh.bounds.mean(0)
    local.apply_translation(-position)
    export_model(Model([Part(editable or 'AeroSlice validation', local)]), project_path, ctx=ctx)
    with zipfile.ZipFile(project_path) as archive:
        members = {name:archive.read(name) for name in archive.namelist()}
    # Native projects distinguish the build object from its mesh part. This avoids
    # importer-dependent centering of a tall direct-mesh object.
    members['3D/Objects/object_1.model'] = members['3D/3dmodel.model']
    production = 'http://schemas.microsoft.com/3dmanufacturing/production/2015/06'
    ET.register_namespace('p',production)
    root = ET.Element(f'{{{CORE}}}model',unit='millimeter',requiredextensions='p')
    # Bambu gates project preset loading on this template marker (bbs_3mf.cpp).
    # Retain it for compatibility and identify the geometry generator separately.
    ET.SubElement(root, f'{{{CORE}}}metadata', name='Application').text=settings.get('_template_application','BambuStudio-02.00.00.00')
    from . import __version__
    ET.SubElement(root, f'{{{CORE}}}metadata', name='AeroSlice:Generator').text=f'AeroSlice Converter {__version__} validation from template'
    ET.SubElement(root, f'{{{CORE}}}metadata', name='BambuStudio:3mfVersion').text='1'
    resources = ET.SubElement(root,f'{{{CORE}}}resources')
    obj = ET.SubElement(resources,f'{{{CORE}}}object',id='2',type='model')
    components = ET.SubElement(obj,f'{{{CORE}}}components')
    ET.SubElement(components,f'{{{CORE}}}component',objectid='1',attrib={f'{{{production}}}path':'/3D/Objects/object_1.model'})
    build = ET.SubElement(root,f'{{{CORE}}}build')
    ET.SubElement(build,f'{{{CORE}}}item',objectid='2',printable='1',
                  transform='1 0 0 0 1 0 0 0 1 '+' '.join(format(float(v),'.15g') for v in position))
    members['3D/3dmodel.model'] = ET.tostring(root,encoding='utf-8',xml_declaration=True)
    members['3D/_rels/3dmodel.model.rels'] = b'<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/Objects/object_1.model" Id="rel1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
    settings = dict(settings)
    settings.pop('_template_application',None)
    settings.update(slicing_mode='regular' if mode == 'regular' else 'even_odd')
    if not editable:settings.update(
                    wall_generator='arachne', enable_arc_fitting='0',
                    xy_contour_compensation='0', xy_hole_compensation='0',
                    elefant_foot_compensation='0', raft_layers='0')
    if layer_bound:
        settings.update(layer_height=str(layer_bound), initial_layer_print_height=str(layer_bound))
    # Variable-layer and object settings from the source project are deliberately not copied.
    with zipfile.ZipFile(project_path, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name,data in members.items():archive.writestr(name,data)
        archive.writestr('Metadata/project_settings.config', json.dumps(settings, ensure_ascii=False))
        config = ET.Element('config')
        obj = ET.SubElement(config, 'object', id='2')
        ET.SubElement(obj, 'metadata', key='name', value=editable or 'AeroSlice validation')
        ET.SubElement(obj, 'metadata', key='extruder', value='1')
        part = ET.SubElement(obj, 'part', id='1', subtype='normal_part')
        ET.SubElement(part, 'metadata', key='name', value=editable or 'AeroSlice validation')
        plate = ET.SubElement(config, 'plate')
        ET.SubElement(plate, 'metadata', key='plater_id', value='1')
        archive.writestr('Metadata/model_settings.config', ET.tostring(config, encoding='utf-8', xml_declaration=True))
    return mesh, settings, offset


MODEL_FEATURES = {'outer wall', 'inner wall', 'overhang wall', 'sparse infill',
                  'internal solid infill', 'top surface', 'bottom surface', 'bridge',
                  'internal bridge', 'gap infill', 'gap fill', 'ironing', 'floating vertical shell'}


def read_model_paths(path, ctx=None, max_moves=5_000_000, tool_offsets=None):
    """No truncation. A missing/unknown feature or an arc cannot prove coverage."""
    ctx = ctx or Context()
    xyz = np.zeros(3)
    absolute, absolute_e, unit, tool = True, True, 1., 0
    epos, debt = defaultdict(float), defaultdict(float)
    feature, layer_z, width, layer_height = '', None, None, None
    layers = defaultdict(list)
    first_model = True
    count = 0
    unknown = set()
    with Path(path).open(encoding='utf-8', errors='replace') as stream:
        for index, raw in enumerate(stream):
            if index % 10000 == 0: ctx.check()
            if raw.startswith('; FEATURE:'):
                feature = raw.partition(':')[2].strip().lower()
                if feature in MODEL_FEATURES and first_model:
                    # Startup macros can hide the matching unretract. They are not model paths.
                    debt.clear(); first_model = False
            elif raw.startswith('; Z_HEIGHT:'):
                layer_z = float(raw.partition(':')[2])
            elif raw.startswith('; LAYER_HEIGHT:'):
                layer_height = float(raw.partition(':')[2])
            elif raw.startswith('; LINE_WIDTH:'):
                width = float(raw.partition(':')[2])
            code = raw.split(';', 1)[0].strip().upper()
            tokens = re.findall(r'([A-Z])\s*([-+]?(?:\d*\.\d+|\d+\.?\d*))', code)
            if not tokens: continue
            command = tokens[0][0] + str(int(float(tokens[0][1])))
            values = {k: float(v) for k, v in tokens[1:]}
            if command == 'G90': absolute = True
            elif command == 'G91': absolute = False
            elif command == 'M82': absolute_e = True
            elif command == 'M83': absolute_e = False
            elif command == 'G20': unit = 25.4
            elif command == 'G21': unit = 1.
            elif command.startswith('T'): tool = int(tokens[0][1])
            elif command == 'G92':
                for i, key in enumerate('XYZ'):
                    if key in values: xyz[i] = values[key] * unit
                if 'E' in values: epos[tool] = values['E'] * unit
            elif command in ('G0', 'G1', 'G2', 'G3'):
                end = xyz.copy()
                for i, key in enumerate('XYZ'):
                    if key in values: end[i] = values[key]*unit + (0 if absolute else xyz[i])
                delta = values.get('E', 0)*unit - (epos[tool] if absolute_e else 0) if 'E' in values else 0.
                if 'E' in values: epos[tool] += delta
                deposited = 0.
                if delta < 0: debt[tool] -= delta
                elif delta > 0:
                    repaid = min(debt[tool], delta); debt[tool] -= repaid; deposited = delta - repaid
                if deposited > 1e-9 and np.linalg.norm(end[:2]-xyz[:2]) > 1e-8:
                    if feature in MODEL_FEATURES:
                        if command in ('G2','G3') or layer_z is None or width is None or layer_height is None:
                            raise GeometryError('模型刀路包含圆弧或缺少层高/线宽标记，不能验证覆盖。')
                        if not .01 <= width <= 10 or not .01 <= layer_height <= .5:
                            raise GeometryError('无效刀路线宽或层高')
                        if abs(end[2]-layer_z) > .002 or abs(xyz[2]-layer_z) > .002:
                            raise GeometryError('模型刀路不是平面分层，不能验证覆盖。')
                        offset = np.zeros(2)
                        if tool_offsets is not None:
                            physical_tool = 0 if len(tool_offsets)==1 else tool
                            if physical_tool < 0 or physical_tool >= len(tool_offsets):
                                raise GeometryError('模型使用未知喷头编号，不能应用喷头坐标偏移。')
                            # P1S T1000/T255 address filament selection, not a second nozzle.
                            offset = np.asarray(tool_offsets[physical_tool],dtype=float)
                        layers[round(layer_z,5)].append([*(xyz[:2]+offset), *(end[:2]+offset), width])
                        count += 1
                        if count > max_moves: raise GeometryError('刀路超过完整验证预算；没有截断后判定通过。')
                    elif feature not in {'custom', 'brim', 'skirt', 'support', 'support interface',
                                         'prime tower', 'flush', 'wipe tower', ''}:
                        unknown.add(feature)
                xyz = end
            elif command in ('G10','G11') and feature in MODEL_FEATURES:
                raise GeometryError('模型使用固件回抽，无法证明有效挤出')
    if unknown: raise GeometryError('未知挤出类型，不能完整验证：' + ', '.join(sorted(unknown)))
    if not layers: raise GeometryError('没有检测到模型挤出路径；启动排料、支撑和裙边不计入。')
    return layers


_MAX_BOUNDARY_SAMPLES = 30_000_000
_BOUNDARY_CHUNK_SIZE = 2048


def _boundary_sample_counts(segments, spacing, remaining):
    """Check the budget before allocating any boundary sample coordinates."""
    counts = np.maximum(1, np.ceil(np.linalg.norm(segments[:, 1]-segments[:, 0], axis=1)/spacing))
    if not np.isfinite(counts).all() or counts.sum() > remaining:
        raise GeometryError('边界采样超过完整验证预算')
    return counts.astype(np.int64)


def _boundary_samples(segments, counts, ctx):
    """Preserve the original start-inclusive, end-exclusive sampling lattice."""
    ends = np.cumsum(counts)
    starts = ends-counts
    for low in range(0, int(ends[-1]), _BOUNDARY_CHUNK_SIZE):
        ctx.check()
        indices = np.arange(low, min(low+_BOUNDARY_CHUNK_SIZE, int(ends[-1])))
        owners = np.searchsorted(ends, indices, side='right')
        delta = segments[owners, 1]-segments[owners, 0]
        yield segments[owners, 0]+delta*(indices-starts[owners])[:, None]/counts[owners, None]


def boundary_coverage(mesh, layers, first_height, layer_height, ctx=None, spacing=.2, tolerance=.1):
    """Sample every material boundary in every expected nonempty slice plane."""
    import shapely
    ctx = ctx or Context()
    ctx.check()
    if (not all(math.isfinite(v) and v > 0 for v in (first_height, layer_height, spacing))
            or not math.isfinite(tolerance) or tolerance < 0):
        raise GeometryError('刀路层高和采样间距必须为有限正数，容差必须为有限非负数')
    if not layers:
        raise GeometryError('没有可检查的模型挤出路径')
    max_z = float(mesh.bounds[1,2])
    count = 1 + max(0, int(math.ceil((max_z-first_height-layer_height/2-1e-6)/layer_height)))
    if count > 10000: raise GeometryError('层数超过完整验证预算')
    planes = np.r_[first_height/2, first_height+(np.arange(count-1)+.5)*layer_height]
    heights = first_height + np.arange(count)*layer_height
    vertex_z = mesh.vertices[:,2]
    records, total, missed = [], 0, 0
    for i, (plane_z, print_z) in enumerate(zip(planes, heights)):
        ctx.check(int(i/max(count,1)*100), f'核对刀路 {i+1}/{count} 层')
        # A cap exactly on the slicing plane has no unique cross section. Use
        # the lower-sided limit rather than counting tangent cap edges as ribs.
        sample_z = plane_z-1e-5
        segments = trimesh.intersections.mesh_plane(mesh, [0,0,1], [0,0,sample_z], cached_dots=vertex_z-sample_z)[:,:,:2]
        if not len(segments): continue
        counts = _boundary_sample_counts(segments, spacing, _MAX_BOUNDARY_SAMPLES-total)
        sample_count = int(counts.sum())
        total += sample_count
        key = min(layers, key=lambda z: abs(z-print_z))
        paths = layers[key] if abs(key-print_z) < .002 else []
        missing = sample_count
        if len(paths):
            paths = np.asarray(paths)
            lines = shapely.linestrings(paths[:,:4].reshape(-1,2,2))
            tree = shapely.STRtree(lines)
            radius = paths[:,4].max()/2+tolerance
            missing = 0
            for xy in _boundary_samples(segments, counts, ctx):
                query_points = shapely.points(xy)
                covered = np.zeros(len(xy), dtype=bool)
                pairs = tree.query(query_points, predicate='dwithin', distance=radius)
                if pairs.size:
                    distance = shapely.distance(query_points[pairs[0]], lines[pairs[1]])
                    hit = distance <= paths[pairs[1],4]/2+tolerance
                    covered[pairs[0,hit]] = True
                missing += int((~covered).sum())
        missed += missing
        records.append(dict(z_mm=round(float(print_z),5), samples=sample_count, missing=missing, extrusion_moves=len(paths)))
    if not total: raise GeometryError('没有可检查的模型截面')
    return dict(status='passed' if missed == 0 else 'failed',
                expected_nonempty_layers=len(records), checked_samples=total, missing_samples=missed,
                coverage_fraction=1-missed/total, spacing_mm=spacing, tolerance_mm=tolerance,plane_lower_limit_mm=1e-5,
                layers=records, note='全部预期非空层的材料边界采样；按各挤出段线宽检查。不是连续体积覆盖证明，也不代表实物打印通过。')


def verify_export(model_path, config, report, workdir, ctx=None):
    ctx = ctx or Context()
    exe, template, settings = validate_config(config)
    workdir = Path(workdir).resolve()
    project = workdir/'validation.3mf'
    layer_bound = report.get('layer_height_mm') if report.get('method') == 'layered_sections' else None
    mesh, settings, offset = make_project(model_path, project, settings, report.get('mode','regular'), layer_bound, ctx)
    output = workdir/'slice'; output.mkdir()
    command = [str(exe), '--debug', '2', '--arrange', '0', '--outputdir', str(output), '--slice', '0', str(project)]
    started = time.monotonic()
    with (workdir/'slicer.log').open('w', encoding='utf-8') as log:
        with external_launch_environment() as env:
            process = subprocess.Popen(command, cwd=workdir, stdout=log, stderr=subprocess.STDOUT,env=env,
                                       creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        try:
            while process.poll() is None:
                ctx.check(0, '拓竹正在实际切片，完成后核对每层边界')
                if time.monotonic()-started > float(config.get('timeout',600)):
                    raise GeometryError('拓竹切片超时；未发布结果')
                time.sleep(.15)
        finally:
            if process.poll() is None:
                process.terminate()
                try: process.wait(timeout=5)
                except subprocess.TimeoutExpired: process.kill(); process.wait()
    if process.returncode != 0:
        detail = ''
        if (output/'result.json').is_file():
            try: detail = str(json.loads((output/'result.json').read_text(encoding='utf-8')).get('error_string',''))[:2000]
            except (ValueError,OSError): pass
        report['slicer_validation'] = dict(status='failed',returncode=process.returncode,error=detail)
        raise GeometryError(f'拓竹切片失败（退出码 {process.returncode}）：{detail}。未发布结果。')
    gcodes = list(output.rglob('*.gcode'))
    if len(gcodes) != 1: raise GeometryError('拓竹未生成唯一的文本模型 G-code，不能验证')
    offsets = [[float(v) for v in str(pair).split('x')] for pair in settings.get('extruder_offset',['0x0'])]
    if any(len(pair)!=2 or not np.isfinite(pair).all() for pair in offsets):
        raise GeometryError('无法读取模板喷头坐标偏移')
    layers = read_model_paths(gcodes[0], ctx, tool_offsets=offsets)
    result = boundary_coverage(mesh, layers, float(settings['initial_layer_print_height']), float(settings['layer_height']), ctx)
    result.update(printer=settings['printer_settings_id'], template_sha256=sha256(template),
                  executable=str(exe),executable_sha256=sha256(exe),gcode_sha256=sha256(gcodes[0]),
                  elapsed_seconds=round(time.monotonic()-started,2),
                  geometry_sha256=sha256(model_path), validation_translation_mm=offset.tolist(),gcode_tool_offsets_mm=offsets,
                  settings={k:settings.get(k) for k in ('printer_model','layer_height','initial_layer_print_height',
                      'slicing_mode','wall_generator','enable_arc_fitting','nozzle_temperature','filament_flow_ratio',
                      'xy_contour_compensation','xy_hole_compensation','elefant_foot_compensation','raft_layers')},
                  scope='仅适用于本次模板及记录的切片设置；换打印机或工艺须重新验证。导出仍是纯几何模型。')
    report['slicer_validation'] = result
    if result['status'] != 'passed':
        bad = [r for r in result['layers'] if r['missing']]
        raise GeometryError(f'刀路覆盖未通过：{len(bad)} 层存在未覆盖边界点，首处 Z={bad[0]["z_mm"]:g} mm。未发布结果。')
    return result
