import plistlib
import pytest
from aeroslice.platform_support import resolve_slicer_executable


def bundle(tmp_path,executable='BambuStudio'):
    root=tmp_path/'Bambu Studio.app';(root/'Contents/MacOS').mkdir(parents=True)
    with (root/'Contents/Info.plist').open('wb') as stream:plistlib.dump({'CFBundleExecutable':executable},stream)
    return root


def test_mac_app_uses_actual_bundle_executable_with_spaces(tmp_path):
    root=bundle(tmp_path);exe=root/'Contents/MacOS/BambuStudio';exe.write_bytes(b'test')
    assert resolve_slicer_executable(root)==exe.resolve()
    assert resolve_slicer_executable(exe)==exe.resolve()


@pytest.mark.parametrize('value',['../outside','/bin/sh','..','bad\\name','',42])
def test_invalid_bundle_executable_is_rejected(tmp_path,value):
    root=bundle(tmp_path,value)
    with pytest.raises(ValueError):resolve_slicer_executable(root)


def test_incomplete_mac_bundle_and_windows_executable(tmp_path):
    root=bundle(tmp_path)
    with pytest.raises(FileNotFoundError):resolve_slicer_executable(root)
    exe=tmp_path/'slicer.exe';exe.touch()
    assert resolve_slicer_executable(exe)==exe.resolve()


@pytest.mark.parametrize('payload',[b'not a plist',plistlib.dumps(['not','a dictionary'])])
def test_corrupt_or_wrong_type_bundle_metadata_is_rejected(tmp_path,payload):
    root=bundle(tmp_path);(root/'Contents/Info.plist').write_bytes(payload)
    with pytest.raises(ValueError):resolve_slicer_executable(root)
