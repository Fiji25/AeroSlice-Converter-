"""Check actual CLI conversion and serialization on a native host or bundle."""
from pathlib import Path
import argparse,json,subprocess,sys,platform
import numpy as np,trimesh
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from aeroslice.core import sha256
from aeroslice.fixtures import sheet
from aeroslice.fileio import load_model


def run(output,executable=None):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False)
    a=sheet(8,10);b=a.copy();b.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[0,0,1]))
    source=output/'crossed sheets.stl';trimesh.util.concatenate([a,b]).export(source);digest=sha256(source)
    command=[str(Path(executable).resolve())] if executable else [sys.executable,str(ROOT/'main.py')]
    results=[]
    for method in ['layered','continuous']:
        args=command+['convert',str(source),'--output',str(output/method),'--reconstruction',method,'--format','stl']
        with (output/(method+'.log')).open('wb') as log:
            process=subprocess.run(args,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=180)
        if process.returncode:raise RuntimeError(f'{method} CLI failed; see {output/(method+".log")}')
        models=list((output/method).rglob('*.stl'))
        assert len(models)==1
        mesh=load_model(models[0],split=False).mesh
        reports=list((output/method).rglob('conversion_report.json'));assert len(reports)==1
        report=json.loads(reports[0].read_text(encoding='utf-8'))
        assert report['status']=='geometry_passed' and len(mesh.faces)>0 and sha256(source)==digest
        if method=='continuous':assert mesh.is_volume
        else:
            # Stacked slabs intentionally touch: welding STL vertices does not
            # produce an ordinary manifold union. Check the actual slab contract.
            assert report['method']=='layered_sections'
            assert all(record['all_sections_covered'] and all(layer['closed_slab'] for layer in record['layers']) for record in report['reconstruction'])
            for z in np.linspace(mesh.bounds[0,2]+.1,mesh.bounds[1,2]-.1,3):
                assert mesh.section(plane_normal=[0,0,1],plane_origin=[0,0,z]) is not None
        results.append(dict(method=method,faces=len(mesh.faces),closed_volume=bool(mesh.is_volume) if method=='continuous' else None,
            closed_layer_slabs=True if method=='layered' else None,source_unchanged=True))
    report=dict(status='engine_smoke_passed',host_system=platform.system(),host_architecture=platform.machine(),
        results=results,gui_render_verified=False,physical_print_verified=False)
    (output/'smoke.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True,type=Path);parser.add_argument('--executable',type=Path)
    args=parser.parse_args();run(args.output,args.executable)
