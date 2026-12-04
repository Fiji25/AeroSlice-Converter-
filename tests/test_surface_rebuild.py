import numpy as np
import pytest
import trimesh
from aeroslice.core import Context,Model,Part,Options,mesh_digest
from aeroslice.fixtures import sheet,holed_sheet
from aeroslice.ready import _rebuild,convert_ready,_native,_repair_generated_surface
from aeroslice.geometry import topology


def test_disputed_source_sign_requires_closed_volume_winding_and_ray_agreement():
    from aeroslice.ready import _recheck_source_signs
    mesh=trimesh.creation.box()
    points=np.array([[0,0,0],[2,0,0]],dtype=float)
    signed=np.array([.5,1.5])
    checked,count=_recheck_source_signs(mesh,_native(mesh),points,signed,.02,Context())
    assert count==1 and checked[0]==-.5 and checked[1]==1.5
    assert np.array_equal(signed,[.5,1.5])
    # A real exterior point remains exterior; open surfaces cannot certify signs.
    mesh.update_faces(np.arange(len(mesh.faces)-1))
    checked,count=_recheck_source_signs(mesh,_native(mesh),points,signed,.02,Context())
    assert count==0 and np.array_equal(checked,signed)


@pytest.mark.parametrize('optimize_paths',[False,True])
def test_distance_surface_preserves_through_hole_and_source(optimize_paths):
    source=holed_sheet();digest=mesh_digest(source)
    output,record=_rebuild(source,.45,.1,Context(),optimize_paths=optimize_paths)
    assert output.is_volume and topology(output)['duplicate_faces']==0
    assert not output.contains([[0,0,0]])[0]
    assert output.contains([[6,0,0]])[0]
    assert record['source_points_outside']==0 and record['unexpected_filled_voids']==0
    assert record['source_points_checked']==len(source.vertices)+len(source.faces)
    assert record['surface_extraction']==('marching_cubes' if optimize_paths else 'dual_marching_cubes')
    assert mesh_digest(source)==digest


def test_generated_fold_is_repaired_without_changing_source():
    from meshlib import mrmeshpy as mm
    source=trimesh.creation.box();vertices=source.vertices.copy()
    vertices[7]=[-.7,-.7,-.7];source.vertices=vertices
    digest=mesh_digest(source);native=_native(source)
    assert len(mm.findSelfCollidingTriangles(mm.MeshPart(native)))>0
    assert _repair_generated_surface(native,Context())>0
    assert native.topology.isClosed()
    assert len(mm.findSelfCollidingTriangles(mm.MeshPart(native)))==0
    assert mesh_digest(source)==digest


@pytest.mark.parametrize('mode',['regular','even-odd'])
def test_nonmanifold_crossed_aircraft_sheets_become_joined_volume(mode):
    a=sheet(8,10);b=a.copy();b.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[0,0,1]))
    source=trimesh.util.concatenate([a,b]);digest=mesh_digest(source)
    result=convert_ready(Model([Part('交叉加强片',source)]),Options(mode=mode,section_count=2))
    assert result.report['method']=='unsigned_distance_thinwall'
    assert result.report['status']=='geometry_passed'
    assert result.model.mesh.is_volume
    assert result.report['comparison']['physical_solid_components']==1
    assert result.report['after']['open_edges']==0
    assert result.report['mode']==mode
    assert result.report['even_odd_recommended']==(mode=='even-odd')
    assert 'layered_requirements' not in result.model.metadata
    assert mesh_digest(source)==digest


def test_continuous_even_odd_respects_surface_and_solid_roles():
    surface=trimesh.creation.box(extents=[3,3,3])
    solid=surface.copy()
    solid.apply_translation([5,0,0])
    model=Model([Part('封闭Surface外皮',surface,'surface'),Part('保留实体',solid,'solid','solid')])
    result=convert_ready(model,Options(mode='even-odd',section_count=1))
    assert not result.model.mesh.contains([[0,0,0]])[0]
    assert result.model.mesh.contains([[1.5,0,0],[5,0,0]]).all()
    kept=next(p.mesh for p in result.model.parts if p.name=='保留实体')
    assert mesh_digest(kept)==mesh_digest(solid)


def test_regular_closed_surface_role_hollows_skin_but_preserves_real_solid():
    surface=trimesh.creation.box(extents=[3,3,3])
    solid=surface.copy();solid.apply_translation([5,0,0])
    model=Model([Part('closed skin',surface,'same','surface'),Part('solid',solid,'same','auto')])
    result=convert_ready(model,Options(section_count=1))
    assert result.report['method']=='unsigned_distance_thinwall'
    assert not result.model.mesh.contains([[0,0,0]])[0]
    assert result.model.mesh.contains([[1.5,0,0],[5,0,0]]).all()
    assert mesh_digest(next(p.mesh for p in result.model.parts if p.name=='solid'))==mesh_digest(solid)


@pytest.mark.parametrize('mode',['regular','even-odd'])
def test_flat_base_restores_original_open_rim_without_filling_the_cavity(mode):
    source=trimesh.creation.box(extents=[3,3,3])
    source.update_faces(np.abs(source.face_normals[:,2])<.5)
    source.remove_unreferenced_vertices()
    digest=mesh_digest(source)
    result=convert_ready(Model([Part('开口盒体',source)]),
                         Options(mode=mode,flat_base=True,section_count=1))
    output=result.model.mesh
    assert output.is_volume and topology(output)['open_edges']==0
    assert output.bounds[0,2]==pytest.approx(source.bounds[0,2])
    assert output.bounds[1,2]>source.bounds[1,2]
    assert result.report['reconstruction'][0]['flat_base_z_mm']==pytest.approx(source.bounds[0,2])
    assert not output.contains([[0,0,source.bounds[0,2]+.05]])[0]
    assert output.contains([[1.5,0,source.bounds[0,2]+.05]])[0]
    assert mesh_digest(source)==digest


def test_flat_base_skips_a_surface_without_a_closed_bottom_rim():
    source=sheet(2,3)
    result=convert_ready(Model([Part('开放加强片',source)]),
                         Options(mode='even-odd',flat_base=True,section_count=1))
    assert result.report['reconstruction'][0]['flat_base_z_mm'] is None
    assert result.model.mesh.bounds[0,2]<source.bounds[0,2]
