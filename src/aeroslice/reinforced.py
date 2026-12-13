"""Build a variable-width material envelope from every source triangle.

Thin rims and tight passages take priority over the room available for infill.
There is deliberately no cap insertion or largest-component extraction.
"""
import numpy as np
import trimesh
from .core import GeometryError


def reinforced(mesh,ctx):
    from meshlib import mrmeshpy as mm,mrmeshnumpy as mn
    from .ready import _native,_repair_generated_surface,_callback
    from scipy.spatial import cKDTree
    step=.225
    start=mesh.bounds[0]-2
    dimensions=np.ceil((mesh.extents+4)/step)
    if not np.isfinite(dimensions).all() or np.prod(dimensions)>700000000 or np.prod(dimensions[1:])>1800000:
        raise GeometryError('模型超出自适应网格预算，未缩放或拆分')
    size=dimensions.astype(int)
    # Three-way joints are boundary edges of individual rib patches as well.
    edges=mesh.edges_unique[np.bincount(mesh.edges_unique_inverse)!=2]
    if not len(edges):
        if not mesh.is_volume:
            raise GeometryError('未检测到可用开放边，请核对模型类型')
        return mesh.copy()
    if mesh.edges_unique_length[np.bincount(mesh.edges_unique_inverse)!=2].sum()>400000:
        raise GeometryError('开放边总长度超过预算')
    pts=[]
    for a,b in mesh.vertices[edges]:
        pts.append(np.linspace(a,b,2+int(np.linalg.norm(a-b)/.18)))
    source=_native(mesh)
    field=np.empty(size,dtype='f4')
    for x in range(0,size[0],16):
        ctx.check(int(x*30/size[0]),'计算全部原始曲面的距离')
        block=field[x:x+16]
        p=mm.MeshToDistanceVolumeParams()
        p.vol.dimensions=mm.Vector3i(*block.shape)
        p.vol.voxelSize=mm.Vector3f.diagonal(step)
        p.vol.origin=mm.Vector3f(*(start+[x*step,0,0]))
        p.dist.signMode=mm.SignDetectionMode.Unsigned
        p.dist.maxDistSq=4.
        p.dist.nullOutsideMinMax=False
        v=mm.meshToDistanceVolume(mm.MeshPart(source),p)
        block[:]=mn.getNumpy3Darray(v)
    # Protect gaps within the part, not just the rims. Where the closest
    # surface changes sides the distance field has a ridge. Detect this
    # before changing any distances; subsample the guard points only.
    for x in range(1,size[0]-1,16):
        ctx.check(30+int(x*8/size[0]),'识别曲面之间的窄缝')
        stop=min(x+16,size[0]-1)
        block=field[x-1:stop+1]
        center=block[1:-1,1:-1,1:-1]
        ridge=np.zeros_like(center,dtype=bool)
        for axis in range(3):
            slices=[slice(1,-1)]*3
            slices[axis]=slice(0,-2)
            left=block[tuple(slices)]
            slices[axis]=slice(2,None)
            right=block[tuple(slices)]
            ridge|=(2*center-left-right > .24*step)
        ids=np.argwhere(ridge & (center>.29) & (center<1.62))
        if len(ids):pts.append((np.unique(ids//2,axis=0)*2+[x,1,1]+1.)*step+start)
    tree=cKDTree(np.vstack(pts))
    for x in range(0,size[0],16):
        ctx.check(38+int(x*22/size[0]),'保留筋板、开口与窄缝')
        block=field[x:x+16]
        mask=np.where(block<1.6)
        xyz=(np.column_stack(mask)+.5)*step+start+[x*step,0,0]
        dist=tree.query(xyz,distance_upper_bound=5,workers=6)[0]
        block[mask]-=np.clip(.24+(dist-2.75)*.5,.24,1.2)
    del tree, pts, source
    vol=mn.simpleVolumeFrom3Darray(field)
    vol.voxelSize=mm.Vector3f.diagonal(step)
    cfg=mm.MarchingCubesParams();cfg.origin=mm.Vector3f(*start)
    cfg.cb=_callback(ctx.scaled(60,65))
    b=mm.marchingCubes(vol,cfg)
    ctx.check(65,'化简保筋网格')
    opt=mm.DecimateSettings();opt.maxError=.045;opt.packMesh=True
    opt.progressCallback=_callback(ctx.scaled(65,69))
    mm.decimateMesh(b,opt)
    for part in mm.MeshComponents.getAllComponents(mm.MeshPart(b)):
        if part.count()<=2 and abs(b.volume(part))<1e-8:b.deleteFaces(part)
    b.pack()
    _repair_generated_surface(b,ctx)
    result=trimesh.Trimesh(mn.getNumpyVerts(b),mn.getNumpyFaces(b.topology))
    if result.volume<0:result.invert()
    if not result.is_watertight:
        _,inv,n=np.unique(np.sort(result.faces,axis=1),axis=0,return_inverse=True,return_counts=True)
        dup=n[inv.ravel()]==2
        groups=inv.ravel()[dup].argsort()
        if dup.any() and np.all(np.linalg.norm(result.triangles_cross[dup][groups].reshape(-1,2,3).sum(1),axis=1)<1e-10):
            result.update_faces(~dup)
            result.remove_unreferenced_vertices()
    ctx.check(79,'检查封闭性和自相交')
    if not result.is_volume or len(mm.findSelfCollidingTriangles(mm.MeshPart(_native(result)))):raise GeometryError('保筋网格未通过封闭检查')
    return result
