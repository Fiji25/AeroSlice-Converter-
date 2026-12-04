"""Reject accidental Intel/Rosetta or unsupported macOS build environments."""
import platform
import sys


def validate_environment(system,machine,mac_version,python_version):
    if system!='Darwin':raise RuntimeError('A native macOS host is required; Windows cannot produce this app bundle.')
    if machine.lower()!='arm64':raise RuntimeError('Use native arm64 Python, not Intel Python or Rosetta.')
    try:version=tuple(int(p) for p in mac_version.split('.')[:2])
    except ValueError:raise RuntimeError('Could not determine the macOS version.') from None
    if version<(14,0):raise RuntimeError('This dependency set targets macOS 14 or newer.')
    if tuple(python_version[:2])!=(3,12):raise RuntimeError('Use Python 3.12 for this tested dependency set.')


def main():
    validate_environment(platform.system(),platform.machine(),platform.mac_ver()[0],sys.version_info)
    print('Native Apple Silicon preflight OK: macOS 14+, ARM64, Python 3.12.')


if __name__=='__main__':
    try:main()
    except RuntimeError as error:raise SystemExit(str(error))
