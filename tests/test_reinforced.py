import numpy as np
import pytest
import trimesh

from aeroslice.core import Context, GeometryError
from aeroslice.reinforced import reinforced
from aeroslice.clearance import inspect, boundary_probes

def sheet(x):
    return trimesh.Trimesh([[x,-7,0],[x,7,0],[x,7,16],[x,-7,16]],
                           [[0,1,2],[0,2,3]],process=False)

def test_guard_retains_disjoint_rib_and_clear_gap():
    mesh=trimesh.util.concatenate([sheet(x) for x in (0,1.3,9)])
    old=mesh.vertices.copy()
    result=reinforced(mesh,Context())
    assert np.array_equal(mesh.vertices,old)
    assert result.is_volume
    audit=inspect(mesh,result,Context())
    assert audit['patches']==3 and audit['air']>0
    assert result.contains([[0,0,8],[1.3,0,8],[9,0,8],[.65,0,8]]).tolist()==[True,True,True,False]

def test_guard_detects_missing_rib():
    mesh=trimesh.util.concatenate([sheet(0),sheet(8)])
    with pytest.raises(GeometryError,match='原曲面未被覆盖'):
        inspect(mesh,reinforced(sheet(0),Context()),Context())

def test_guard_keeps_open_tube_and_rejects_cap():
    tube=trimesh.creation.cylinder(radius=5,height=14,sections=32)
    open_tube=tube.copy()
    open_tube.update_faces(abs(open_tube.face_normals[:,2])<.01)
    open_tube.remove_unreferenced_vertices()
    output=reinforced(open_tube,Context())
    assert not output.contains([[0,0,0],[0,0,6.95]]).any()
    assert inspect(open_tube,output,Context())['air']>0
    plugs=trimesh.creation.cylinder(radius=6,height=16,sections=32)
    with pytest.raises(GeometryError,match='开口附近被占用'):
        inspect(open_tube,plugs,Context())

def test_guard_closed_body_unchanged():
    closed=trimesh.creation.box()
    assert np.array_equal(reinforced(closed,Context()).vertices,closed.vertices)
    assert not len(boundary_probes(closed))
