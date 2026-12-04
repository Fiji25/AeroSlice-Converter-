from pathlib import Path
import importlib.util
import pytest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('mac_preflight',ROOT/'tools/macos_preflight.py')
preflight=importlib.util.module_from_spec(spec);spec.loader.exec_module(preflight)


@pytest.mark.parametrize('system,machine,mac,python',[
    ('Windows','AMD64','',(3,12)),('Darwin','x86_64','14.0',(3,12)),
    ('Darwin','arm64','13.6',(3,12)),('Darwin','arm64','14.0',(3,11)),
    ('Darwin','arm64','unknown',(3,12)),
])
def test_native_mac_build_rejects_wrong_host_arch_os_and_python(system,machine,mac,python):
    with pytest.raises(RuntimeError):preflight.validate_environment(system,machine,mac,python)


def test_supported_native_apple_silicon_environment():
    assert preflight.validate_environment('Darwin','arm64','14.7',(3,12,9)) is None
    assert preflight.validate_environment('Darwin','arm64','26.0',(3,12,9)) is None


def test_macos_runtime_pins_match_main_dependency_versions():
    def pins(name):return set(line.strip() for line in (ROOT/name).read_text(encoding='utf-8').splitlines() if '==' in line and not line.startswith('#'))
    assert pins('requirements-macos.txt')=={line for line in pins('requirements.txt') if not line.startswith(('pytest==','pyinstaller=='))}
