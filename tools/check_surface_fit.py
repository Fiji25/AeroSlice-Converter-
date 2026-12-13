"""Measure actual offset at area-uniform surface samples on a thin-wall STL."""
import argparse
import json
from pathlib import Path
import numpy as np
import trimesh
from meshlib import mrmeshpy as mm
from aeroslice.fileio import load_model
from aeroslice.ready import _native


def measure(mesh, reference, thickness):
    # Use the same distribution and seed for both exported meshes.
    points, _ = trimesh.sample.sample_surface(mesh, 50000, seed=42)
    part = mm.MeshPart(reference)
    distances = np.sqrt([mm.findProjection(mm.Vector3f(*p), part).distSq for p in points])
    error = np.abs(distances - thickness / 2)
    return dict(sample_count=len(points), mean_absolute_error_mm=float(error.mean()),
                median_mm=float(np.median(error)), p95_mm=float(np.quantile(error,.95)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('outputs', type=Path, nargs='+')
    parser.add_argument('--thickness', type=float, default=.45)
    args = parser.parse_args()
    native = _native(load_model(args.source, split=False).mesh)
    for path in args.outputs:
        model = load_model(path, split=False, max_faces=1500000)
        print(json.dumps(measure(model.mesh, native, args.thickness)))
