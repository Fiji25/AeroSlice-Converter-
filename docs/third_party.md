# 开源组件与规范

运行时使用 NumPy（BSD）、SciPy（BSD）、Trimesh（MIT）、Manifold3D（Apache-2.0）、Shapely（BSD及GEOS的LGPL）、Rtree（MIT及libspatialindex的MIT）、defusedxml（PSF）、PySide6/Qt（LGPLv3/GPLv3/商业授权）、PyQtGraph（MIT）、PyOpenGL（BSD）。实际分发许可文本保存在组件dist-info与打包的licenses目录中；分发前应按实际用途满足相应许可证要求。

Qt按动态库随目录分发，保留DLL与插件，以便在满足许可证条件时更换动态组件。项目自有合成几何CC0，商业航模源文件不包含在分发包中。

参考的一级资料：

- [3MF Core Specification](https://github.com/3MFConsortium/spec_core/blob/master/3MF%20Core%20Specification.md)
- [3MF Production Extension](https://github.com/3MFConsortium/spec_production)
- [Manifold项目及算法](https://manifoldcad.org/docs/html/)
- [Trimesh布尔运算接口](https://trimesh.org/trimesh.boolean.html)
- [Qt for Python](https://doc.qt.io/qtforpython-6/)
- [PyQtGraph OpenGL](https://pyqtgraph.readthedocs.io/en/latest/api_reference/3dgraphics/index.html)
- [PrusaSlicer源代码](https://github.com/prusa3d/PrusaSlicer)

切片器实际调用能力以本机--help检测和保留的console.log为准，不依赖网页推断未安装版本的参数。
