from pathlib import Path
from aeroslice.core import Context
from aeroslice.editable import create
from aeroslice.fileio import load_model
from aeroslice import editable
import zipfile,json

def test_guard_project(tmp_path, monkeypatch):
    import trimesh
    def sheet(x):
        return trimesh.Trimesh([[x,-7,0],[x,7,0],[x,7,16],[x,-7,16]],
                               [[0,1,2],[0,2,3]],process=False)
    source=tmp_path/'two-tabs.stl'
    trimesh.util.concatenate([sheet(-4),sheet(4)]).export(source)
    original=source.read_bytes()
    settings=dict(printable_area=['0x0','256x0','256x256','0x256'],printable_height='256',layer_height='.25',
                  initial_layer_print_height='.25',wall_loops='1',sparse_infill_density='0%')
    monkeypatch.setattr(editable,'validate_config',lambda x:(None,None,settings.copy()))
    args=dict(path=str(source),folder=str(tmp_path),geometry='guard',config={},
              settings=dict(wall_loops='2',top_shell_layers='4',bottom_shell_layers='3',
                            inner_wall_line_width='0.42',outer_wall_line_width='0.42',sparse_infill_density='12%'))
    result=create(args,Context())
    assert result['audit']['patches']==2 and result['audit']['air']>0
    assert source.read_bytes()==original
    with zipfile.ZipFile(result['path']) as file:
        cfg=json.loads(file.read('Metadata/project_settings.config'))
        assert cfg['slicing_mode']=='even_odd'
        assert all(cfg[k]==v for k,v in args['settings'].items())
    mesh=load_model(Path(result['path']),split=False).mesh
    assert mesh.is_volume and mesh.body_count==2
