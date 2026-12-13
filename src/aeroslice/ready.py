"""One-click export: exact closed meshes or bounded unsigned-distance thin walls.

Unsigned distance thickens the original surfaces, including internal sheets. It
does not classify the enclosed aircraft cavity as material or cap its openings.
Reconstruction is approximate and moves exterior surfaces by half the thickness.
"""
from collections import defaultdict
import itertools
import time
import numpy as np
import trimesh
from .core import Context,Options,Model,Part,GeometryError,mesh_digest
from .geometry import canonical,infer_role,topology
from .analysis import analyze
from .converters import convert,Conversion


def _native(mesh):
    from meshlib import mrmeshnumpy as mn
    result=mn.meshFromFacesVerts(np.array(mesh.faces,dtype=np.int32,order='C',copy=True),
                                np.array(mesh.vertices,dtype=np.float32,order='C',copy=True))
    if result.topology.numValidFaces()!=len(mesh.faces):
        raise GeometryError('几何引擎未接收全部源三角面，已停止导出')
    return result


def _callback(ctx):
    last=[-1,0.]
    def callback(p):
        if ctx.cancel.is_set():return False
        value=int(p*100);now=time.monotonic()
        if value>last[0] or now-last[1]>.5:
            last[:]=[value,now];ctx.check(value,'处理连续曲面薄壁')
        return True
    return callback


def _clean_surface(mesh):
    m=canonical(mesh)
    cyclic=np.array([np.roll(f,-np.argmin(f)) for f in m.faces])
    _,keep=np.unique(cyclic,axis=0,return_index=True)
    removed=len(m.faces)-len(keep)
    m.update_faces(np.sort(keep));m.remove_unreferenced_vertices()
    return m,removed


def _voxel_size(area,thickness,resolution):
    voxel=min(resolution,thickness/4)
    required=np.sqrt(area/10_000_000)
    # Prefer four grid cells across the wall. For oversized parts keep at
    # least three, bounded by the requested resolution and the grid budget.
    adjusted=float(np.ceil(required*10000)/10000)
    if voxel<required and adjusted<=min(resolution*1.5,thickness/3,.2):
        voxel=adjusted
    if voxel<.02 or area/voxel**2>10_000_000:
        raise GeometryError('该壁厚/精度会产生过大的重建网格，请提高曲面重建精度数值或增加壁厚')
    return voxel


def _repair_generated_surface(mesh,ctx):
    """Replace only local self-intersecting patches on the generated solid."""
    from meshlib import mrmeshpy as mm
    pairs=mm.findSelfCollidingTriangles(mm.MeshPart(mesh));initial=len(pairs)
    for steps in (8,16,24):
        if not len(pairs):break
        settings=mm.SelfIntersections.Settings()
        settings.method=mm.FixSelfIntersectionMethod.Relax
        settings.relaxIterations=steps
        settings.maxExpand=1
        mm.localFixSelfIntersections(mesh,settings);ctx.check()
        pairs=mm.findSelfCollidingTriangles(mm.MeshPart(mesh))
        ctx.check(71,f'局部平顺后余下 {len(pairs)} 对交叠')
    for expand in (3,4):
        if not len(pairs):break
        ctx.check(71,f'修复生成薄壁的局部交叠：{len(pairs)} 对')
        settings=mm.SelfIntersections.Settings()
        settings.method=mm.FixSelfIntersectionMethod.CutAndFill
        settings.maxExpand=expand;settings.touchIsIntersection=False
        mm.localFixSelfIntersections(mesh,settings);ctx.check()
        pairs=mm.findSelfCollidingTriangles(mm.MeshPart(mesh))
    if len(pairs):raise GeometryError(f'生成薄壁仍有{len(pairs)}对自相交面，未导出')
    mesh.pack()
    return initial


def _recheck_source_signs(mesh,native,points,signed,tolerance,ctx):
    """Resolve disputed pseudonormal signs, without accepting uncovered points.

    A nearest-face pseudonormal can classify an interior point as exterior at a
    concave junction. Only correct it on a closed, outward-oriented volume when
    both winding number and an independent ray-parity query confirm containment.
    """
    from meshlib import mrmeshpy as mm
    candidates=np.flatnonzero(signed>tolerance)
    if not len(candidates) or not mesh.is_volume:return signed,0
    ctx.check(79,f'复核局部内外判定：{len(candidates)} 个源点')
    vectors=mm.std_vector_Vector3_float()
    for point in points[candidates]:vectors.append(mm.Vector3f(*point))
    winding=mm.std_vector_float()
    mm.FastWindingNumber(native).calcFromVector(winding,vectors,8.,mm.FaceId(),_callback(ctx.scaled(79,80)))
    values=np.array(list(winding))
    inside=mesh.contains(points[candidates])
    confirmed=candidates[(values>.95)&(values<1.05)&inside]
    checked=signed.copy();checked[confirmed]=-checked[confirmed]
    return checked,len(confirmed)


def _restore_flat_base(source, solid, ctx):
    """Trim generated material below an existing closed, planar bottom rim."""
    import manifold3d as md
    import shapely

    z_base = float(source.bounds[0, 2])
    open_edges = source.edges_unique[np.bincount(source.edges_unique_inverse) == 1]
    points = source.vertices[open_edges]
    on_base = (np.abs(points[:, :, 2] - z_base) <= 1e-5).all(axis=1)
    if not on_base.any() or solid.bounds[0, 2] >= z_base:
        return solid, None

    lines = shapely.linestrings(points[on_base, :, :2])
    outline = shapely.union_all(lines)
    closed_regions = shapely.polygonize(shapely.get_parts(outline))
    if closed_regions.is_empty:
        return solid, None

    ctx.check(71, '保留原始平底，去除重建时向下延伸的材料')
    manifold = md.Manifold(md.Mesh64(np.array(solid.vertices, dtype=np.float64, order='C', copy=True),
                                     np.array(solid.faces, dtype=np.uint64, order='C', copy=True)))
    if manifold.status() != md.Error.NoError:
        raise GeometryError('平底处理无法读取生成薄壁，请取消平底选项后核对底面')
    clipped = manifold.trim_by_plane((0, 0, 1), z_base)
    ctx.check()
    if clipped.status() != md.Error.NoError or clipped.is_empty():
        raise GeometryError('平底处理未形成有效实体，请取消平底选项后核对底面')

    data = clipped.to_mesh64()
    # Validate at STL coordinate precision. A cut may leave triangles whose
    # distinct double-precision vertices become identical when serialized.
    vertices = data.vert_properties[:, :3].astype(np.float32)
    result = canonical(trimesh.Trimesh(vertices, data.tri_verts, process=False))
    faces = np.sort(result.faces, axis=1)
    keep = (np.diff(faces, axis=1) != 0).all(axis=1)
    if not keep.all():
        result.update_faces(keep)
        result.remove_unreferenced_vertices()
    return result, z_base


def _refine_offset(solid, source_native, thickness, voxel, ctx):
    """Correct distance-field ripples without averaging across creases or ribs."""
    from meshlib import mrmeshpy as mm
    source_part = mm.MeshPart(source_native)
    vertices = np.asarray(solid.vertices)
    faces = np.asarray(solid.faces)
    half = thickness / 2
    limit = min(voxel * .25, thickness * .05)
    candidate = vertices.copy()
    directions = np.zeros_like(vertices)
    for i, point in enumerate(vertices):
        if i % 2048 == 0:
            ctx.check(71, f'贴合原始曲面 {i:,}/{len(vertices):,}')
        hit = mm.findProjection(mm.Vector3f(*point), source_part)
        q = hit.proj.point
        directions[i] = point - (q.x, q.y, q.z)
    distances = np.linalg.norm(directions, axis=1)
    directions /= np.maximum(distances, 1e-12)[:, None]
    # Require every incident face to agree with the source offset direction.
    # This locks sharp lips, junctions and ambiguous nearest-surface switches.
    locked = np.abs(distances - half) > limit
    normals = solid.face_normals
    for column in faces.T:
        alignment = np.einsum('ij,ij->i', normals, directions[column])
        locked[column[alignment < np.cos(np.deg2rad(15))]] = True
    # A decimated vertex can compensate for chord error across a long face.
    # Fit a normal correction with three interior quadrature points per face.
    # Restrict the correction to the interval from the vertex to its ideal
    # offset, so fitting the interior cannot amplify a vertex's own error.
    target = half - distances
    active = (~locked) & (np.abs(target) > 1e-6)
    touched = np.flatnonzero(active[faces].any(axis=1))
    numerator = np.zeros(len(vertices))
    denominator = np.zeros(len(vertices))
    weights = np.full((3, 3), 1/6) + np.eye(3) * .5
    for start in range(0, len(touched), 4096):
        ctx.check(71, f'核对曲面内部 {start:,}/{len(touched):,}')
        ids = touched[start:start+4096]
        corners = faces[ids]
        probes = weights @ vertices[corners]
        errors = half - np.sqrt(np.fromiter(
            (mm.findProjection(mm.Vector3f(*p), source_part).distSq
             for p in probes.reshape(-1, 3)), dtype=float)).reshape(-1, 3)
        area = solid.area_faces[ids, None]
        np.add.at(numerator, corners, area * (errors @ weights))
        np.add.at(denominator, corners, area * ((active[corners] @ weights) @ weights))
    fit = numerator / np.maximum(denominator, 1e-20)
    step = np.clip(fit, np.minimum(0, target), np.maximum(0, target))
    free = active & (np.abs(step) > 1e-6)
    candidate[free] = (vertices[free] + directions[free] * step[free,None]).astype(np.float32)
    # Protect skinny triangles too. Reverting one face may affect a neighbour.
    for _ in range(5):
        ctx.check()
        a, b, c = (candidate[column] for column in faces.T)
        cross = np.cross(b-a, c-a)
        projected = np.einsum('ij,ij->i', cross, normals)
        bad = ((projected < solid.area_faces) |
               (projected < np.linalg.norm(cross, axis=1) * .985))
        if not bad.any():
            break
        candidate[faces[bad]] = vertices[faces[bad]]
    else:
        return solid, dict(moved=0, reason='局部三角面变化过大，保留原始重建')
    movement = np.linalg.norm(candidate - vertices, axis=1)
    moved = int(np.count_nonzero(movement))
    if not moved:
        return solid, dict(moved=0, reason='无须调整或属于受保护区域')
    result = trimesh.Trimesh(candidate, faces, process=False)
    if (movement.max() > limit or not result.is_volume or
            len(mm.findSelfCollidingTriangles(mm.MeshPart(_native(result))))):
        return solid, dict(moved=0, reason='贴合后几何检查未通过，保留原始重建')
    return result, dict(moved=moved, max_move_mm=float(movement.max()), limit_mm=limit)


def _fair_skin(solid, source_native, thickness, voxel, ctx):
    """Damp short-wavelength normal variation, never moving along the skin."""
    from meshlib import mrmeshpy as mm
    from scipy.sparse import coo_matrix
    vertices = np.asarray(solid.vertices)
    faces = np.asarray(solid.faces)
    original_normals = solid.face_normals
    # Angle weighting avoids domination by one large neighbour of a sliver.
    normals = np.zeros_like(vertices)
    angles = solid.face_angles
    for k, col in enumerate(faces.T):
        np.add.at(normals, col, original_normals * angles[:, k, None])
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-15)
    locked = np.zeros(len(vertices), dtype=bool)
    for col in faces.T:
        dot = np.einsum('ij,ij->i', normals[col], original_normals)
        locked[col[dot < np.cos(np.deg2rad(12))]] = True
    # A one-ring, inverse-square weighted umbrella operator limits the
    # influence of long diagonals. Freeze junctions, including their first ring.
    a = faces.ravel()
    b = faces[:, [1,2,0]].ravel()
    weight = 1 / np.maximum(np.sum((vertices[a] - vertices[b])**2, axis=1), (.2*voxel)**2)
    adjacency = coo_matrix((weight,(a,b)),shape=(len(vertices),)*2).tocsr()
    adjacency = adjacency + adjacency.T
    locked |= (adjacency @ locked.astype(float)) > 0
    norm = np.asarray(adjacency.sum(axis=1)).ravel()
    locked |= norm == 0
    delta = np.zeros(len(vertices))
    limit = min(.12*voxel, .025*thickness)
    bound = np.full(len(vertices),limit)
    for k, col in enumerate(faces.T):
        edge = vertices[faces[:,k-1]] - vertices[faces[:,(k+1)%3]]
        height = 2*solid.area_faces/np.maximum(np.linalg.norm(edge,axis=1),1e-12)
        np.minimum.at(bound,col,.03*height)
    points = vertices.copy()
    for _ in range(4):
        ctx.check()
        lap = (adjacency @ points)/np.maximum(norm[:,None],1e-15) - points
        delta += .45 * np.einsum('ij,ij->i',lap,normals)
        delta[locked] = 0
        delta = np.clip(delta, -bound, bound)
        points = vertices + delta[:,None] * normals
    # Stay near the actual source offset. Do not reshape recessed joints.
    mp = mm.MeshPart(source_native)
    moved = np.flatnonzero(np.abs(delta)>1e-6)
    candidate = vertices.copy()
    for start in range(0,len(moved),4096):
        ctx.check(71, f'平顺外皮 {start:,}/{len(moved):,}')
        ids = moved[start:start+4096]
        proposed = points[ids].astype(np.float32)
        distance = np.sqrt(np.fromiter((mm.findProjection(mm.Vector3f(*p),mp).distSq
                                       for p in proposed),dtype=float))
        keep = np.abs(distance - thickness/2) <= limit
        candidate[ids[keep]] = proposed[keep]
    for _ in range(6):
        ctx.check()
        p,q,r = (candidate[col] for col in faces.T)
        cross = np.cross(q-p,r-p)
        projected = np.einsum('ij,ij->i',cross,original_normals)
        bad = ((projected < solid.area_faces) |
               (projected < np.linalg.norm(cross,axis=1)*.995))
        if not bad.any():
            break
        candidate[faces[bad]] = vertices[faces[bad]]
    else:
        return solid, dict(moved=0,reason='局部面形变化过大，保留精细网格')
    movement = np.linalg.norm(candidate - vertices, axis=1)
    count = int(np.count_nonzero(movement))
    if not count:
        return solid, dict(moved=0,reason='无可平顺区域')
    result = trimesh.Trimesh(candidate,faces,process=False)
    if (movement.max() > limit+1e-5 or not result.is_volume or
            len(mm.findSelfCollidingTriangles(mm.MeshPart(_native(result))))):
        return solid, dict(moved=0,reason='局部平顺未通过几何检查，保留精细网格')
    return result, dict(moved=count, max_move_mm=float(movement.max()), limit_mm=limit)


def _rebuild(mesh,thickness,resolution,ctx,*,flat_base=False,optimize_paths=True,refine_surface=True,smooth_skin=True):
    from meshlib import mrmeshpy as mm,mrmeshnumpy as mn
    source,duplicates=_clean_surface(mesh)
    voxel=_voxel_size(source.area,thickness,resolution)
    if voxel>resolution:ctx.check(0,f'模型较大，重建精度自适应为{voxel:.4f} mm')
    try:
        native=_native(source)
    except GeometryError:
        # Unsigned distance only needs the triangles. Separate their indices
        # where non-manifold connectivity would discard some source faces.
        coords = np.array(source.triangles, dtype=np.float32).reshape(-1, 3)
        indices = np.arange(len(coords), dtype=np.int32).reshape(-1, 3)
        native = mn.meshFromFacesVerts(indices, coords)
        if native.topology.numValidFaces() != len(source.faces):
            raise
        restored = mn.getNumpyVerts(native)[mn.getNumpyFaces(native.topology)]
        if not np.array_equal(restored, coords.reshape(-1, 3, 3)):
            raise GeometryError('源三角面坐标核对失败')
        ctx.check(0, '按完整三角面坐标计算无符号距离')
    params=mm.OffsetParameters();params.voxelSize=voxel
    params.signDetectionMode=mm.SignDetectionMode.Unsigned
    params.callBack=_callback(ctx.scaled(0,25))
    extraction=mm.mcOffsetMesh if optimize_paths else mm.offsetMesh
    try:out=extraction(mm.MeshPart(native),thickness/2,params)
    except RuntimeError:
        ctx.check();raise
    ctx.check(25,'压缩曲面网格')
    # First reduce the dense distance grid conservatively. An aggressive single
    # collapse pass can fold tiny cells at intersecting walls.
    first=mm.DecimateSettings();first.maxError=min(.015,voxel*.15,thickness*.04);first.packMesh=True
    if smooth_skin:
        first.maxError *= .65
    first.progressCallback=_callback(ctx.scaled(25,55))
    mm.decimateMesh(out,first);ctx.check()
    settings=mm.DecimateSettings();settings.maxError=min(.03,voxel*.3,thickness*.08)
    settings.stabilizer=.00001;settings.maxTriangleAspectRatio=40
    settings.maxAngleChange=.2;settings.minFacesInPart=12;settings.packMesh=True
    if smooth_skin:
        settings.maxError *= .55
        settings.maxAngleChange = .12
        settings.maxTriangleAspectRatio = 16
        settings.stabilizer = .00008
    settings.progressCallback=_callback(ctx.scaled(55,70))
    mm.decimateMesh(out,settings);ctx.check()
    # Larger parts can retain many tiny cells after the first two passes. Apply
    # bounded extra reduction, then repeat the same geometry checks below.
    for error,angle in ((.04,.25),(.05,.3)):
        count=out.topology.numValidFaces()
        if count<=1_500_000:break
        ctx.check(70,f'大模型网格压缩：{count:,}面')
        settings.maxError=min(error,voxel*.5,thickness*.12)
        settings.maxAngleChange=angle
        settings.maxDeletedFaces=count-1_350_000
        settings.progressCallback=_callback(ctx.scaled(70,71))
        mm.decimateMesh(out,settings);ctx.check()
    pairs=mm.findSelfCollidingTriangles(mm.MeshPart(out))
    relaxed_pairs=len(pairs)
    if pairs:
        relaxation=mm.SelfIntersections.Settings();relaxation.method=mm.FixSelfIntersectionMethod.Relax
        relaxation.relaxIterations=5;relaxation.maxExpand=2
        mm.localFixSelfIntersections(out,relaxation);ctx.check()
    # A collapse can leave two coincident opposite triangles enclosing zero volume.
    # Remove only these generated null boundaries, never an input component.
    removed_null=0
    for component in mm.MeshComponents.getAllComponents(mm.MeshPart(out)):
        if component.count()<=2 and abs(out.volume(component))<1e-8:
            removed_null+=component.count();out.deleteFaces(component)
    out.pack()
    repaired_pairs=_repair_generated_surface(out,ctx)
    mesh_out=trimesh.Trimesh(np.array(mn.getNumpyVerts(out),copy=True),
                             np.array(mn.getNumpyFaces(out.topology),copy=True),process=False)
    refinement = None
    if refine_surface:
        mesh_out, refinement = _refine_offset(mesh_out, native, thickness, voxel, ctx)
        if refinement['moved']:
            out = _native(mesh_out)
    fairing = None
    if smooth_skin:
        mesh_out, fairing = _fair_skin(mesh_out, native, thickness, voxel, ctx)
        if fairing['moved']:
            out = _native(mesh_out)
    flat_base_z=None
    if flat_base:
        mesh_out,flat_base_z=_restore_flat_base(source,mesh_out,ctx)
        if flat_base_z is not None:
            out=_native(mesh_out)
    # Optional local QA artifact, disabled in normal application runs.
    import os
    if cache:=os.environ.get('AEROSLICE_QA_CACHE'):
        np.savez(cache,vertices=mesh_out.vertices,faces=mesh_out.faces)
    if len(mesh_out.faces)>1_500_000:
        raise GeometryError(f'重建网格仍有{len(mesh_out.faces):,}面，超过150万面限制，未导出')
    mp,sp=mm.MeshPart(out),mm.MeshPart(native)
    ctx.check(72,'核对全部源顶点及面心')
    points=np.vstack([source.vertices,source.triangles_center])
    signed=[]
    for i,point in enumerate(points):
        if i%2048==0:ctx.check(72+int(8*i/len(points)),'核对原始结构覆盖')
        signed.append(mm.findSignedDistance(mm.Vector3f(*point),mp).dist)
    signed=np.array(signed)
    raw_max_signed=float(signed.max())
    signed,sign_corrections=_recheck_source_signs(mesh_out,out,points,signed,voxel*.2,ctx)
    # Check the reverse direction too: surface proximity alone cannot prove that
    # a closed aircraft cavity has remained empty, so probe remote void locations.
    sample=mesh_out.vertices[np.linspace(0,len(mesh_out.vertices)-1,min(20000,len(mesh_out.vertices)),dtype=int)]
    distance=np.sqrt([mm.findProjection(mm.Vector3f(*p),sp).distSq for p in sample])
    limit=thickness/2+np.sqrt(3)*voxel+settings.maxError
    voids=[]
    for point in itertools.product(*(np.linspace(a,b,9)[1:-1] for a,b in zip(*source.bounds))):
        if mm.findProjection(mm.Vector3f(*point),sp).distSq>limit**2:
            voids.append(mm.findSignedDistance(mm.Vector3f(*point),mp).dist)
    if np.any(signed>voxel*.2):raise GeometryError('重建未覆盖全部源顶点/面心，拒绝导出缺失结构的模型')
    if distance.max()>limit or any(d<-voxel*.2 for d in voids):
        raise GeometryError('重建偏差或空腔抽样检查失败，拒绝导出')
    if abs(mesh_out.volume)>source.area*thickness*1.5:
        raise GeometryError('实体体积异常增大，拒绝导出可能实心化的模型')
    return mesh_out,dict(voxel_mm=voxel,requested_resolution_mm=resolution,precision_adjusted=bool(voxel>resolution),decimation_error_mm=settings.maxError,
        flat_base_z_mm=flat_base_z, surface_refinement=refinement, skin_fairing=fairing,
        surface_extraction='marching_cubes' if optimize_paths else 'dual_marching_cubes',
        duplicate_source_faces_removed=duplicates,generated_zero_volume_faces_removed=removed_null,
        generated_intersection_pairs_relaxed=relaxed_pairs,
        generated_intersection_pairs_repaired=repaired_pairs,
        source_pseudonormal_sign_corrections=sign_corrections,raw_max_source_signed_distance_mm=raw_max_signed,
        containment_recheck='positive candidates on a closed volume require winding beta=8 in (0.95,1.05) AND independent ray parity',
        source_points_checked=len(points),source_points_outside=0,output_surface_samples=len(distance),
        max_surface_distance_mm=float(distance.max()),mean_surface_distance_mm=float(distance.mean()),
        allowed_surface_distance_mm=limit,void_probes=len(voids),unexpected_filled_voids=0,
        caveat='双侧薄壁近似重建；外轮廓增加约半个壁厚；小于壁厚/网格精度的间隙可能变化；空腔为抽样检查')


def _certify(source,output,options,ctx,started,method,records,hashes):
    from meshlib import mrmeshpy as mm
    ctx.check(80,'检查封闭实体及全部三角面自相交')
    natives=[];physical=0
    for part in output.parts:
        t=topology(part.mesh)
        if not part.mesh.is_volume or any(t[k] for k in ('open_edges','nonmanifold_edges','duplicate_faces','degenerate_faces')):
            raise GeometryError(f'{part.name} 未形成有效封闭薄壁实体')
        native=_native(part.mesh);natives.append(native)
        pairs=mm.findSelfCollidingTriangles(mm.MeshPart(native),_callback(ctx.scaled(80,85)))
        ctx.check()
        if len(pairs):raise GeometryError(f'{part.name} 仍有{len(pairs)}对自相交面，拒绝导出')
        physical+=sum(native.volume(c)>1e-8 for c in mm.MeshComponents.getAllComponents(mm.MeshPart(native)))
    before=analyze(source,options,ctx.scaled(85,88),quick=True)
    after=analyze(output,options,ctx.scaled(88,97),quick=True)
    for p in after['parts']:
        p['self_intersections']=dict(status='complete_native',tested_pairs=None,pairs=[],note='MeshLib BVH全网格相交检查；排除仅接触')
    volume=sum(abs(p.mesh.volume) for p in output.parts)
    maximum=max((r.get('max_surface_distance_mm',0.) for r in records),default=0.)
    mean=float(np.mean([r.get('mean_surface_distance_mm',0.) for r in records])) if records else 0.
    comparison=dict(original_bounds_mm=source.mesh.bounds.tolist(),output_bounds_mm=output.mesh.bounds.tolist(),
        original_closed_volume_mm3=sum(abs(p.mesh.volume) for p in source.parts if p.mesh.is_volume),
        output_volume_mm3=volume,estimated_mass_g=volume/1000*options.density,
        mass_conditions=f'材料密度{options.density:g}g/cm³；按实体体积估算，实际耗材以切片为准',
        sampled_exterior_max_mm=maximum,sampled_exterior_mean_mm=mean,exterior_within_tolerance=True,
        deviation_scope='距离场模式：输出表面2万点到源曲面的距离；源全部顶点及面心须位于实体内。闭合网格保留模式：坐标未改变。非全局Hausdorff证明。',
        structure_samples=records,uncovered_source_parts=[],physical_solid_components=physical,
        boundary_components=after['connected_components'],connections_status='仅同一源组内合并；不同build实例保持独立',
        unintended_fill_check='未执行开放边封孔；无符号距离只对曲面周围建立薄壁，空腔另做抽样检查')
    unchanged=hashes==[mesh_digest(p.mesh) for p in source.parts]
    if not unchanged:raise GeometryError('源网格发生变化')
    actions=['原有封闭实体原尺寸导出'] if method=='preserved_closed_mesh' else [
        f'复杂曲面以{options.thickness:g}mm双侧薄壁实体化；外轮廓约向外偏移{options.thickness/2:g}mm',
        '核对全部源顶点/面心、输出表面抽样距离及空腔抽样；未逐三角形单独加厚或填实空腔']
    if options.flat_base:
        for record in records:
            z=record['flat_base_z_mm']
            if z is None:
                actions.append(f"{record['name']} 未检测到可截平的闭合底边，采用常规连续薄壁")
            else:
                actions.append(f"{record['name']} 已保留原始平底，Z={z:.5f} mm")
    if records and options.optimize_paths:
        actions.append('按距离场直接提取连续薄壁，再执行受限减面及完整几何检查')
    for record in records:
        fair = record.get('skin_fairing')
        if fair:
            detail = (f"调整 {fair['moved']:,} 个顶点，最大位移 {fair['max_move_mm']:.5f} mm"
                      if fair['moved'] else fair['reason'])
            actions.append(f"{record['name']} 精细平顺 · {detail}")
        fit = record.get('surface_refinement')
        if fit:
            detail = (f"调整 {fit['moved']:,} 个顶点，最大位移 {fit['max_move_mm']:.5f} mm"
                      if fit['moved'] else fit['reason'])
            actions.append(f"{record['name']} 曲面贴合 · {detail}")
    return Conversion(output,dict(mode=options.mode,method=method,thickness_mm=options.thickness,
        options=options.__dict__,status='geometry_passed',before=before,after=after,comparison=comparison,
        actions=actions,issues=[],reconstruction=records,even_odd_recommended=options.mode=='even-odd',
        source_mesh_sha256=hashes,source_mesh_unchanged=True,
        structure_loss='全部源顶点及面心覆盖检查通过；孔槽细节受壁厚与重建精度影响，非无损转换',
        elapsed_seconds=round(time.monotonic()-started,3),
        slicer_validation={'status':'not_run','note':'几何通过不等于实际切片/打印通过'}))


def convert_ready(model,options=None,ctx=None,auto_surface=True,resolution=.1):
    options,ctx=options or Options(),ctx or Context();options.validate()
    if options.reconstruction=='layered':
        from .layered import convert_layered
        return convert_layered(model,options,ctx)
    if model.metadata.get('layered_requirements'):
        raise GeometryError('这是已转换的逐层成品；连续重建必须重新导入原始Surface模型，不能再次加厚逐层成品。')
    if not np.isfinite(resolution) or not .04<=resolution<=.2:raise GeometryError('曲面重建精度必须为0.04–0.20 mm')
    if sum(len(p.mesh.faces) for p in model.parts)>options.max_faces:raise GeometryError('输入总面数超过处理限制')
    started=time.monotonic();hashes=[mesh_digest(p.mesh) for p in model.parts]
    automatic=auto_surface and all(p.role in ('auto','surface','solid','keep') for p in model.parts)
    rebuild_for_even_odd=options.reconstruction=='continuous' and options.mode=='even-odd' and automatic
    if options.flat_base and not automatic:
        raise GeometryError('平底处理需要自动判断并启用双侧薄壁；已有实体请选择保留闭合实体')
    if options.mode!='regular' and not rebuild_for_even_odd:
        if any(not p.mesh.is_volume for p in model.parts):
            raise GeometryError('此模型含开放曲面。使用连续薄壁与Even-Odd时，请选自动判断并启用双侧薄壁；精确偏移请用Regular。')
        return convert(model,options,ctx)
    if not rebuild_for_even_odd and all(p.mesh.is_volume and p.role in ('auto','solid','keep') for p in model.parts):
        output=Model([p.copy() for p in model.parts],model.source,model.warnings.copy())
        return _certify(model,output,options,ctx,started,'preserved_closed_mesh',[],hashes)
    requires_rebuild=rebuild_for_even_odd or options.flat_base or any(p.role=='surface' or
        (p.role=='auto' and not p.mesh.is_volume and infer_role(p.mesh)[0]=='unknown') for p in model.parts)
    if any(p.role=='surface' for p in model.parts) and not automatic:
        raise GeometryError('Surface外皮类型需要启用复杂曲面自动转为双侧薄壁')
    if not (automatic and requires_rebuild):
        try:return convert(model,options,ctx)
        except GeometryError:
            if not automatic:raise
    groups=defaultdict(list)
    for i,p in enumerate(model.parts):groups[p.group if options.merge else str(i)].append(p)
    out=[];records=[]
    for i,(group,parts) in enumerate(groups.items()):
        if not rebuild_for_even_odd and all(p.mesh.is_volume and p.role!='surface' for p in parts):out.extend(p.copy() for p in parts);continue
        kept=[p for p in parts if p.role in ('solid','keep') or
              (not rebuild_for_even_odd and p.role=='auto' and p.mesh.is_volume)]
        if any(not p.mesh.is_volume for p in kept):raise GeometryError('待保留零件仍为开放曲面，请勾选转换或指定正确结构类型')
        out.extend(p.copy() for p in kept)
        surfaces=[p for p in parts if p.role in ('auto','surface') and all(p is not k for k in kept)]
        if not surfaces:continue
        joined=trimesh.util.concatenate([p.mesh for p in surfaces])
        result,record=_rebuild(joined,options.thickness,resolution,ctx.scaled(int(75*i/len(groups)),int(75*(i+1)/len(groups))),
                               flat_base=options.flat_base,optimize_paths=options.optimize_paths,
                               refine_surface=options.refine_surface,smooth_skin=options.smooth_skin)
        record.update(name=surfaces[0].name,group=group,source_parts=[p.name for p in surfaces])
        records.append(record);out.append(Part(surfaces[0].name+' [薄壁成品]',result,group,'solid'))
    method='unsigned_distance_thinwall' if records else 'preserved_closed_mesh'
    return _certify(model,Model(out,model.source,model.warnings.copy()),options,ctx,started,method,records,hashes)
