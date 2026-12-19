# V15 · 将十件静态样品导出为 FBX 和 GLB

在 Windows 的 PowerShell 里，从仓库根目录运行。`$bl` 为 Blender 4.5.17 的可执行文件，`$assets` 为本版 `scenery.blend`，`$dest` 指向新目录。脚本会重置后台会话的场景，按对象读取素材库，不保存库文件。只使用本机 Blender 附带的导出器、NumPy 和仓库中的 FBX 规范化函数。

```powershell
& $bl -b --factory-startup --disable-autoexec --python-exit-code 3 -P v15/exchange/export.py -- $assets $dest
& $bl -b --factory-startup --disable-autoexec --python-exit-code 3 -P v15/exchange/export.py -- $assets $dest --verify-only
```

第一行在临时目录生成十对文件，每件另开空场景回读。通过后交付 `manifest.json` 和可点击各文件的 `report.md`。第二行在同版 Blender 中重读现有输出，对比校验值和报告。整个目录可以移走，复验时仍需原始素材库。纯 Python 负例测试可用 `python -B -m pytest -q -p no:cacheprovider v15/exchange`。

- 选取风车、农舍、谷仓、车、栎树、柳树、松树、草甸、麦田和古树，具体变体和档位见 `checks.SAMPLES`。每件仅含一档静态几何，顶点相对各自的地面原点，没有素材浏览器中的展示平移。报告的高度包含埋在地下的根部。
- FBX 使用厘米和 +Z 竖轴，GLB 使用米和 +Y 竖轴。检查二进制单位、文件坐标、世界空间包围盒、逐角位置、三角形连接和绕序、UV、材质使用。顶点允许因材质或 UV 接缝而拆分。空间分量容差为 0.00002 米，UV 分量容差为 0.000003。
- UV0 放基础表面，UV1 放独立岛，部分屋面保留第三套 UV。基础色源于 Blender 材质视口色。贴图、玻璃、植物透光、风化和其他复杂节点需要在目标引擎重做。导出不含 LOD 组合、碰撞或散布。UE 编辑器和实机帧率未测。
