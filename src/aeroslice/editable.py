"""Editable Bambu projects. Exterior-only is deliberately opt-in."""
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import trimesh
from .core import GeometryError
from .verification import make_project,validate_config

def exterior(mesh,ctx):
    from meshlib import mrmeshpy as mm,mrmeshnumpy as mn
    from .ready import _native,_repair_generated_surface
    ctx.check(5,'提取主外形')
    if mesh.is_volume:
        return mesh.copy()
    patches=mesh.split(only_watertight=False,repair=False)
    if not patches:raise GeometryError('无有效外形')
    skin=max(patches,key=lambda p:p.area)
    if not skin.is_winding_consistent:skin.fix_normals()
    a=_native(skin)
    for edge in a.topology.findHoleRepresentiveEdges():
        ctx.check()
        mm.fillHole(a,edge)
    a.pack()
    if not a.topology.isClosed():raise GeometryError('外形无法闭合')
    if a.volume()<0:a.topology.flipOrientation()
    return remesh(a,ctx)

def remesh(a,ctx):
    from meshlib import mrmeshpy as mm,mrmeshnumpy as mn
    from .ready import _callback
    params=mm.OffsetParameters()
    params.voxelSize=.35
    params.signDetectionMode=mm.SignDetectionMode.WindingRule
    params.callBack=_callback(ctx.scaled(15,55))
    b=mm.mcOffsetMesh(mm.MeshPart(a),0,params)
    cfg=mm.DecimateSettings()
    cfg.maxError=.025
    cfg.packMesh=True
    cfg.progressCallback=_callback(ctx.scaled(55,72))
    mm.decimateMesh(b,cfg)
    return finish(b,ctx)

def finish(b,ctx):
    from meshlib import mrmeshpy as mm,mrmeshnumpy as mn
    from .ready import _native,_repair_generated_surface
    region=max(mm.MeshComponents.getAllComponents(mm.MeshPart(b)),key=lambda x:abs(b.volume(x)))
    b=b.cloneRegion(region)
    _repair_generated_surface(b,ctx)
    result=trimesh.Trimesh(np.array(mn.getNumpyVerts(b)),np.array(mn.getNumpyFaces(b.topology)))
    if result.volume<0:result.invert()
    if not result.is_volume or len(mm.findSelfCollidingTriangles(mm.MeshPart(_native(result)))):
        raise GeometryError('外形未通过封闭或自相交检查')
    return result

def create(args,ctx):
    _,_,settings=validate_config(args['config'])
    settings.update(args['settings'])
    folder=Path(args['folder']).resolve()
    folder.mkdir(parents=True,exist_ok=True)
    src=Path(args['path'])
    mode=args.get('geometry', 'exterior' if args.get('exterior') else 'original')
    name=src.stem+{'guard':'_保筋开口','exterior':'_外形试验','original':'_原拓扑'}[mode]+'_奇偶'
    audit=None
    with TemporaryDirectory(dir=folder) as tmp:
        path=src
        if mode!='original':
            from .fileio import load_model
            mesh=load_model(src,ctx,max_faces=1500000,split=False).mesh
            if mode=='guard':
                from .reinforced import reinforced
                solid=reinforced(mesh,ctx.scaled(10,68))
            else:
                solid=exterior(mesh,ctx)
            path=Path(tmp)/'body.stl'
            solid.export(path)
            if mode=='guard':
                from .clearance import inspect
                actual=load_model(path,ctx.scaled(68,70),max_faces=3000000,split=False).mesh
                if not actual.is_volume:
                    raise GeometryError('序列化后未闭合，未发布项目')
                audit=inspect(mesh,actual,ctx.scaled(70,86))
            ctx.check(87,'写入可调外形')
        project=Path(tmp)/'draft.3mf'
        make_project(path,project,settings,'even-odd',ctx=ctx.scaled(87,98),editable=name)
        ctx.check()
        for i in range(10000):
            dest=folder/(name+('' if not i else f'_{i}')+'.3mf')
            try:
                with dest.open('xb') as f:f.write(project.read_bytes())
            except FileExistsError:continue
            return dict(path=str(dest),audit=audit,geometry=mode)
        raise GeometryError('输出目录重名文件过多')
