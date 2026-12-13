"""Check sampled material and free space. No CAD semantics are inferred."""
import numpy as np
from trimesh.sample import sample_surface
from .core import GeometryError
from .ready import _native, _callback


def boundary_probes(patch):
    """Extend each boundary edge out of its incident triangle and around the rim."""
    inverse = patch.edges_unique_inverse
    ids = np.flatnonzero(np.bincount(inverse)[inverse] == 1)
    if not len(ids):
        return np.empty((0, 3))
    edges = patch.vertices[patch.edges[ids]]
    tangent = edges[:, 1] - edges[:, 0]
    normal = patch.face_normals[ids // 3]
    ray = np.cross(tangent, normal)
    norm = np.linalg.norm(ray, axis=1)
    if np.any(norm < 1e-12):
        raise GeometryError('存在退化边，无法核对开口')
    ray /= norm[:, None]
    count = np.ceil(np.linalg.norm(tangent, axis=1) / .25).astype(int)
    if count.sum() > 200000:
        raise GeometryError('单片开口边长超出检查预算')
    off = np.arange(count.sum()) - np.repeat(count.cumsum()-count, count) + .5
    centers = np.repeat(edges[:, 0], count, axis=0)
    centers += np.repeat(tangent / count[:, None], count, axis=0) * off[:, None]
    ray = np.repeat(ray, count, axis=0)
    normal = np.repeat(normal, count, axis=0)
    probes = [centers + ray * r for r in (.5, .65, 1., 1.6, 2.4)]
    for angle in np.arange(1, 8) * np.pi / 4:
        probes.append(centers + .65 * (ray*np.cos(angle) + normal*np.sin(angle)))
    return np.vstack(probes)


def inspect(source, result, ctx):
    """Fail closed if source samples are lost or original rim clearances are filled."""
    from meshlib import mrmeshpy as mr, mrmeshnumpy as mn
    src, dst = _native(source), _native(result)
    winding = None

    def distances(mesh, pts):
        vectors = mn.fromNumpyArray(np.ascontiguousarray(pts, dtype='f4'))
        return np.asarray(mr.findSignedDistances(mesh, mr.VertCoords(vectors)).vec).copy()

    def check_side(pts, material):
        nonlocal winding
        if not len(pts):
            return
        signed = distances(dst, pts)
        if not np.isfinite(signed).all():
            raise GeometryError('无法核对曲面采样距离')
        candidates = np.flatnonzero(signed >= 0 if material else signed <= 0)
        if not len(candidates):
            return
        # A pseudonormal sign alone is ambiguous at nearby concave surfaces.
        if winding is None:
            winding = mr.FastWindingNumber(dst)
        values = mr.std_vector_float()
        vectors = mn.fromNumpyArray(np.ascontiguousarray(pts[candidates], dtype='f4'))
        winding.calcFromVector(values, vectors, 8., mr.FaceId(), _callback(ctx))
        valid = np.asarray(values) > .95 if material else np.asarray(values) < .05
        if not valid.all():
            x, y, z = pts[candidates[~valid][0]]
            reason = '原曲面未被覆盖' if material else '开口附近被占用'
            raise GeometryError(f'{reason}，位置 ({x:.3f}, {y:.3f}, {z:.3f}) mm，未发布项目')

    patches = sorted(source.split(only_watertight=False, repair=False), key=lambda p: -p.area)
    if sum(len(p.faces) for p in patches) != len(source.faces):
        raise GeometryError('核对分片面数不符')
    rng = np.random.default_rng(42)
    total = free = 0
    for i, p in enumerate(patches):
        ctx.check(int(100*i/len(patches)), f'核对曲面及开口 {i+1}/{len(patches)}')
        if p.area > 500000:
            raise GeometryError('单个曲面面积超出核对预算')
        points = np.vstack([p.vertices, p.triangles_center,
                            p.vertices[p.edges_unique].mean(1),
                            sample_surface(p, round(p.area*3), seed=rng)[0]])
        check_side(points, True)
        total += len(points)
        probes = boundary_probes(p)
        if len(probes):
            d = distances(src, probes)
            if not np.isfinite(d).all():
                raise GeometryError('未能检查原始开口')
            air = probes[abs(d) > .4]
            check_side(air, False)
            free += len(air)
    return dict(patches=len(patches), material=total, air=free)
