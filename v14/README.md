# 希干希纳全城白模 · V14 第 01–02 批

本阶段对应 [M5 批次表](../v13/docs/shiganshina_rollout.md) 的石桥压力测试和全区地块试排。用户确认布局后才开始两门与主街精修。仅限希干希纳，三墙全图另有[独立复核要求](../v13/docs/pre_world_review.md)。

## 看模型

完整解压后双击 `index.html`。在总平面点房屋或输入楼号，切换两种密度。打开“白模对照”，拖动分隔线比较同一机位的左右两幅图。主街店面偏宽，西翼街坊的差异更明显。

- `compact/shiganshina-compact.blend` 为 966 栋方案，含原 120 栋。
- `wide/shiganshina-wide.blend` 为 796 栋方案，含原 120 栋。
- 两个白模均可单独用 Blender 4.5.17 打开，内置模型和白模材料。默认从全城相机看。鼠标移到三维区域，按小键盘 0 退出取景。按住中键拖动旋转，Shift 加中键平移，滚轮缩放。在右上角大纲搜索楼号，选中房屋，用小键盘句点聚焦。没有小键盘时可用“视图”菜单中的相机和聚焦功能。
- `bridge/Start-Bridge.cmd` 单独进入有材质的 M4 石桥样板。等贴图加载后按 F6，再用 WASD 和鼠标，Esc 停步。可走范围限原 200 × 200 m。详见[石桥实测与启动说明](bridge/report.md)。
- `plan.json` 含逐街段容量、楼号与院落轮廓。`cells.json` 记录地块覆盖格、门口归属格、裁切后的碰撞面及桥东索引试算。桥东试算只用于检查空间索引，实走另见石桥报告。

## 从本地源码重建

在仓库根目录使用 Python 3.11 或更新版本和 Blender 4.5.17 LTS。先修改示例中的路径。所有输出指定到仓库外的新目录。两种白模仅需本仓库的 `v13/spec`、`v13/tools` 和 `v14`，不打开任何旧版场景。

```powershell
$blender = "D:/Blender/blender.exe"
python -B v14/build.py --blender "$blender" --output "D:/AOT/study" --repeat "D:/AOT/rebuild"
```

- 加 `--render` 使用 CUDA 依次渲染两套全景、主街和西侧街坊。单独渲染可在 Blender 的 `-P v14/clay/render.py -- <输出目录> overview street west` 之后明确加 `--cpu`。
- 加 `--m4 "D:/AOT/M4"` 自动出图并复测旧样板，最后生成离线页。此选项另需完整的 M4 晨景包、Windows 图形桌面、已安装的 Playwright 及其 Chromium。它在新进程里实际跑测试，计时会随硬件与后台负载变化。已发布测试的说明保存在 `bridge/report.md`，不能把原数据当成新一轮测试结论。
- `--repeat` 另建一套白模，对照地块、网格和 UV 指纹、房屋碰撞、分格。只对照场景内容，Blender 内部保存元数据可能随文件而异。
- [路网和地块算法](layout/README.md)说明如何单独重排。样板保留原有 H001–H120，其他编号按各自方案排列。跨方案不要将同一新增序号视为同一地址。优先核对 `stable_id`、门口位置和所属街段。
- [本次报告](report.md)列出画面、计时、限制与待选方案。

## 本地复验

以下命令需 pytest、Ruff。最后一行复核已生成的页面与全部实拍图，需要 Playwright 和 Chromium。

```powershell
$env:PYTHONPATH = "$PWD/v14;$PWD/v13/tools"
python -B -m pytest -q v14
ruff check v14
ruff format --check v14
python -B v14/review/verify.py --output "D:/AOT/study"
```
