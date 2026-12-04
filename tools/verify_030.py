"""Personal release QA; original aircraft files and template are never packaged."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from aeroslice.core import Options,Context,write_json,sha256
from aeroslice.batch import process_file


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--input',required=True,type=Path)
    p.add_argument('--template',required=True,type=Path)
    p.add_argument('--exe',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    ctx=Context(progress=lambda v,t:print(f'{v}% {t}',flush=True) if v%10==0 else None)
    try:
        result,paths=process_file(a.input,a.output,Options(flat_base=True,section_count=3),fmt='stl',ctx=ctx,
             verification=dict(executable=str(a.exe),template=str(a.template)))
        print(json.dumps(dict(status=result.report['slicer_validation']['status'],paths=[str(x) for x in paths]),ensure_ascii=True))
    except Exception as error:
        print(f'{type(error).__name__}: {error}',flush=True)
        return 2
    return 0


if __name__=='__main__':raise SystemExit(main())
