"""Native ARM64 build. Never presents a Windows-built archive as a Mac app."""
from pathlib import Path
import hashlib,json,os,platform,subprocess,sys,tempfile
from macos_preflight import validate_environment

ROOT=Path(__file__).resolve().parents[1]


def main():
    validate_environment(platform.system(),platform.machine(),platform.mac_ver()[0],sys.version_info)
    def run(args,**kwargs):subprocess.run([str(a) for a in args],cwd=ROOT,check=True,**kwargs)
    run([sys.executable,'-m','pip','install','--only-binary=:all:','-r','requirements.txt'])
    temporary_root=ROOT/'.tmp/macos-build';temporary_root.mkdir(parents=True,exist_ok=True)
    temp=Path(tempfile.mkdtemp(prefix='run-',dir=temporary_root))
    run([sys.executable,'-m','pytest','-q','--basetemp',temp/'pytest'],env=dict(os.environ,QT_QPA_PLATFORM='offscreen'))
    run([sys.executable,'tools/native_smoke.py','--output',temp/'source-smoke'])
    run([sys.executable,'-m','PyInstaller','--noconfirm','--distpath','dist_macos','--workpath',temp/'pyinstaller','AeroSliceConverter-macOS.spec'],
        env=dict(os.environ,MACOSX_DEPLOYMENT_TARGET='14.0'))
    bundle=ROOT/'dist_macos/AeroSlice Converter.app'
    cli=bundle/'Contents/MacOS/AeroSliceCLI'
    run(['lipo','-verify_arch','arm64',bundle/'Contents/MacOS/AeroSliceConverter'])
    run(['lipo','-verify_arch','arm64',cli])
    run(['codesign','--verify','--deep','--strict',bundle])
    run([sys.executable,'tools/native_smoke.py','--output',temp/'bundle-smoke','--executable',cli])
    version={};exec((ROOT/'src/aeroslice/__init__.py').read_text(encoding='utf-8'),version)
    archive=ROOT/'dist_macos'/f'AeroSliceConverter_{version["__version__"]}_macOS_arm64.zip'
    resolved=subprocess.check_output([sys.executable,'-m','pip','freeze'],cwd=ROOT,text=True)
    (ROOT/'dist_macos/requirements-macos-resolved.txt').write_text(resolved,encoding='utf-8')
    run(['ditto','-c','-k','--sequesterRsrc','--keepParent',bundle,archive])
    h=hashlib.sha256()
    with archive.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    report=dict(version=version['__version__'],platform='macOS',architecture='arm64',minimum_macos='14.0',
        python=platform.python_version(),source_tests_passed=True,source_engine_smoke_passed=True,
        bundled_engine_smoke_passed=True,gui_render_verified=False,real_model_slicing_verified=False,
        developer_id_signed=False,apple_notarized=False,redistribution_authorization_resolved=False,
        archive=archive.name,sha256=h.hexdigest())
    (ROOT/'dist_macos/build_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    archive.with_suffix('.sha256').write_text(h.hexdigest()+'  '+archive.name+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    try:main()
    except RuntimeError as error:raise SystemExit(str(error))
