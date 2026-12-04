"""Platform-specific paths without changing conversion geometry."""
from pathlib import Path
import plistlib
import os
import sys
from contextlib import contextmanager


@contextmanager
def external_launch_environment():
    """Do not inject the frozen application's Qt/DLL paths into an external slicer.

    https://pyinstaller.org/en/stable/common-issues-and-pitfalls.html
    """
    env = os.environ.copy()
    bundle = getattr(sys,'_MEIPASS',None)
    if bundle:
        base = os.path.normcase(os.path.abspath(bundle)) + os.sep
        def bundled(value):
            return os.path.normcase(os.path.abspath(value)).startswith(base)
        env['PATH'] = os.pathsep.join(p for p in env.get('PATH','').split(os.pathsep) if p and not bundled(p))
        for key in ('QT_PLUGIN_PATH','QT_QPA_PLATFORM_PLUGIN_PATH','QML2_IMPORT_PATH'):
            if key in env and any(bundled(p) for p in env[key].split(os.pathsep)):env.pop(key)
        if os.name!='nt':
            if 'LD_LIBRARY_PATH_ORIG' in env:env['LD_LIBRARY_PATH']=env['LD_LIBRARY_PATH_ORIG']
            else:env.pop('LD_LIBRARY_PATH',None)
    reset = bool(bundle and os.name=='nt')
    if reset:
        import ctypes
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    try:yield env
    finally:
        if reset:ctypes.windll.kernel32.SetDllDirectoryW(str(bundle))


def resolve_slicer_executable(value):
    path=Path(value).expanduser().resolve()
    if path.is_dir() and path.suffix.lower()=='.app':
        info=path/'Contents/Info.plist'
        try:
            with info.open('rb') as stream:metadata=plistlib.load(stream)
        except (OSError,ValueError,plistlib.InvalidFileException) as error:
            raise ValueError('无法读取切片器 .app 的 Contents/Info.plist') from error
        if not isinstance(metadata,dict):raise ValueError('切片器 .app 的 Info.plist 必须是字典。')
        executable=metadata.get('CFBundleExecutable')
        if not isinstance(executable,str) or not executable or '/' in executable or '\\' in executable or executable in ('.','..'):
            raise ValueError('切片器 .app 的 CFBundleExecutable 无效')
        path=path/'Contents/MacOS'/executable
    if not path.is_file():raise FileNotFoundError('请选择有效的切片器程序；macOS 可选择 .app 应用包。')
    return path.resolve()
