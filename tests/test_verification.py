from pathlib import Path
from threading import Event
import json
import zipfile
import numpy as np
import pytest
import trimesh
from aeroslice.core import Model, Part, Context, Cancelled, GeometryError
from aeroslice.converters import Conversion
from aeroslice.batch import save_conversion
from aeroslice.fileio import export_model
from aeroslice.verification import read_model_paths, boundary_coverage, make_project, validate_config


def test_model_parser_excludes_brim_and_retract_only_moves(tmp_path):
    file=tmp_path/'path.gcode'
    file.write_text('''M83
G1 Z0.2
; Z_HEIGHT: 0.2
; LAYER_HEIGHT: 0.2
; LINE_WIDTH: 0.4
; FEATURE: Brim
G1 X10 E1
; FEATURE: Outer wall
G1 X20 E1
G1 E-1
G1 X30 E0.5
G1 X40 E0.5
G1 X50 E1
''')
    layers=read_model_paths(file)
    assert layers == {.2:[[10,0,20,0,.4],[40,0,50,0,.4]]}
    file.write_text(file.read_text().replace('G1 X50 E1','G2 X50 E1'))
    with pytest.raises(GeometryError,match='圆弧'):read_model_paths(file)


def paths_square(size,z):
    s=size/2
    return {z:[[-s,-s,s,-s,.4],[s,-s,s,s,.4],[s,s,-s,s,.4],[-s,s,-s,-s,.4]]}


def test_boundary_check_detects_missing_layer_and_internal_rib():
    mesh=trimesh.creation.box(extents=[10,10,.4]);mesh.apply_translation([0,0,.2])
    paths={**paths_square(10,.2),**paths_square(10,.4)}
    passed=boundary_coverage(mesh,paths,.2,.2)
    assert passed['status']=='passed' and passed['expected_nonempty_layers']==2
    assert boundary_coverage(mesh,paths_square(10,.2),.2,.2)['status']=='failed'
    rib=trimesh.creation.box(extents=[.45,6,.4]);rib.apply_translation([0,0,.2])
    combined=trimesh.util.concatenate([mesh,rib])
    report=boundary_coverage(combined,paths,.2,.2)
    assert report['status']=='failed' and report['missing_samples']>0


def test_first_layer_height_can_differ():
    mesh=trimesh.creation.box(extents=[10,10,.5]);mesh.apply_translation([0,0,.25])
    report=boundary_coverage(mesh,{**paths_square(10,.3),**paths_square(10,.5)},.3,.2)
    assert report['status']=='passed' and report['expected_nonempty_layers']==2


def test_failed_validation_publishes_nothing_and_preserves_existing(tmp_path,monkeypatch):
    result=Conversion(Model([Part('box',trimesh.creation.box())]),{'status':'geometry_passed'})
    original=tmp_path/'existing.stl';original.write_bytes(b'untouched')
    def fail(*args,**kwargs):raise GeometryError('missing rib')
    monkeypatch.setattr('aeroslice.verification.verify_export',fail)
    with pytest.raises(GeometryError,match='missing rib'):
        save_conversion(result,tmp_path,verification={'template':'test'},write_report=False)
    assert list(tmp_path.iterdir())==[original] and original.read_bytes()==b'untouched'


def test_verified_output_is_exact_staged_file(tmp_path,monkeypatch):
    result=Conversion(Model([Part('box',trimesh.creation.box())]),{'status':'geometry_passed'})
    expected=[]
    def passed(path,*args,**kwargs):
        expected.append(Path(path).read_bytes())
        return dict(status='passed',expected_nonempty_layers=1)
    monkeypatch.setattr('aeroslice.verification.verify_export',passed)
    paths=save_conversion(result,tmp_path,verification={'template':'test'},write_report=False)
    assert paths[0].read_bytes()==expected[0]
    assert result.report['slicer_validation']['status']=='passed'
    assert len(list(tmp_path.iterdir()))==1


def test_project_has_only_output_geometry_and_preserves_material_settings(tmp_path):
    source=tmp_path/'box.stl';project=tmp_path/'project.3mf'
    export_model(Model([Part('box',trimesh.creation.box())]),source)
    settings=dict(printable_area=['0x0','256x0','256x256','0x256'],printable_height='250',
                  nozzle_temperature=['250'],filament_flow_ratio=['1'],slicing_mode='even_odd')
    mesh,used,offset=make_project(source,project,settings,'regular')
    assert np.allclose(mesh.bounds[:,2],[0,1]) and np.allclose(offset,[128,128,.5])
    assert used['nozzle_temperature']==['250'] and used['filament_flow_ratio']==['1']
    assert used['slicing_mode']=='regular' and used['enable_arc_fitting']=='0'
    with zipfile.ZipFile(project) as z:
        assert 'Metadata/project_settings.config' in z.namelist()
        assert len([n for n in z.namelist() if n.endswith('.model')])==2
        xml=z.read('3D/3dmodel.model')
        assert b'BambuStudio-' in xml and b'AeroSlice:Generator' in xml
    from aeroslice.fileio import load_model
    assert np.allclose(load_model(project,split=False).mesh.bounds,mesh.bounds)


def test_geometry_only_template_is_rejected(tmp_path):
    path=tmp_path/'model.3mf';export_model(Model([Part('box',trimesh.creation.box())]),path)
    with pytest.raises((GeometryError,KeyError)):
        validate_config(dict(executable=__file__,template=str(path)))


def test_cli_default_continuous_and_explicit_export_scope():
    from aeroslice.cli import parser
    args=parser().parse_args(['convert','test.stl','--output','out','--geometry-only'])
    assert args.reconstruction=='continuous'
    with pytest.raises(SystemExit):parser().parse_args(['convert','test.stl','--output','out'])


def test_single_nozzle_ams_selection_uses_physical_offset(tmp_path):
    file=tmp_path/'offset.gcode'
    file.write_text('''T1000
M83
G1 X10 Y20 Z0.2
; Z_HEIGHT: 0.2
; LAYER_HEIGHT: 0.2
; LINE_WIDTH: 0.4
; FEATURE: Outer wall
G1 X20 E1
''')
    assert read_model_paths(file,tool_offsets=[[0,2]])[.2]==[[10,22,20,22,.4]]
    with pytest.raises(GeometryError,match='喷头编号'):
        read_model_paths(file,tool_offsets=[[0,2],[1,0]])


def test_gui_default_requires_config_or_explicit_geometry_only(monkeypatch):
    from PySide6.QtWidgets import QApplication
    from aeroslice.gui import Window
    app=QApplication.instance() or QApplication([])
    window=Window()
    try:
        window.verify_executable='';window.verify_template=''
        with pytest.raises(GeometryError,match='先选择'):window.verification_config()
        window.verify_before_export.setChecked(False)
        assert window.verification_config() is None
    finally:window.close()
