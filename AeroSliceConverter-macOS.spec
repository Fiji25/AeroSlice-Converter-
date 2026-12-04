# Build on native Apple Silicon only, with tools/build_macos.py.
from pathlib import Path
import platform,runpy,sys
from PyInstaller.utils.hooks import collect_all,collect_dynamic_libs,collect_submodules,copy_metadata

if sys.platform!='darwin' or platform.machine()!='arm64':
    raise RuntimeError('The macOS bundle must be built with native Apple Silicon Python.')
root=Path(SPECPATH)
version=runpy.run_path(str(root/'src/aeroslice/__init__.py'))['__version__']
datas=[];binaries=[];hiddenimports=[]
for package in ('pyqtgraph','OpenGL','manifold3d','rtree','trimesh','shapely','meshlib'):
    d,b,h=collect_all(package);datas+=d;binaries+=b;hiddenimports+=h
binaries+=collect_dynamic_libs('meshlib')
for distribution in ('numpy','scipy','trimesh','networkx','manifold3d','meshlib-core','shapely','rtree',
                     'defusedxml','PySide6-Essentials','shiboken6','pyqtgraph','PyOpenGL'):
    datas+=copy_metadata(distribution)
datas+=[(str(root/name),'.') for name in ('README.md','THIRD_PARTY_NOTICES.md','requirements-macos.txt')]
datas+=[(str(root/'docs'),'docs')]
hiddenimports+=collect_submodules('numpy.f2py')
hiddenimports+=['networkx','PySide6.QtOpenGL','PySide6.QtOpenGLWidgets','scipy.sparse.csgraph','scipy.spatial._ckdtree','meshlib.mrmeshpy','meshlib.mrmeshnumpy']
a=Analysis([str(root/'main.py')],pathex=[str(root/'src')],datas=datas,binaries=binaries,hiddenimports=hiddenimports,
    excludes=['PyQt5','PyQt6','PySide2','tkinter','matplotlib','pandas','IPython','jupyter','pytest'])
pyz=PYZ(a.pure)
gui=EXE(pyz,a.scripts,[],exclude_binaries=True,name='AeroSliceConverter',console=False,argv_emulation=False,
    target_arch='arm64',debug=False,strip=False,upx=False)
cli=EXE(pyz,a.scripts,[],exclude_binaries=True,name='AeroSliceCLI',console=True,
    target_arch='arm64',debug=False,strip=False,upx=False)
coll=COLLECT(gui,cli,a.binaries,a.datas,strip=False,upx=False,name='AeroSliceConverter_'+version+'_macOS_arm64')
bundle=BUNDLE(coll,name='AeroSlice Converter.app',version=version,bundle_identifier='org.aeroslice.converter',
    info_plist={'CFBundleShortVersionString':version,'LSMinimumSystemVersion':'14.0','NSHighResolutionCapable':True,
                'NSHumanReadableCopyright':'See README and THIRD_PARTY_NOTICES for project and dependency terms.'})
