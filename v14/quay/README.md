# 第十四版 04 批　希干希纳运河两岸

本目录对应 [全城计划](../../v13/docs/shiganshina_rollout.md) 的第 04 批。模型和渲染图放在独立的交付目录。这里保存生成器、验收脚本和[本批实测记录](report.md)。

## 看图和步行

- 解压主包后打开 `index.html`。按左右键翻图，选「原位对照」拖动分界线查看旧桥。选「步行视角」后，点地图上的数字可以看相应的实际视口画面。
- Windows 上用 Blender 4.5.17 LTS。双击 `Start-Walk.cmd`，将鼠标放进三维画面，按 **F6**。按 **P** 从桥西开始走，经过西码头、桥东街口、东货台到北闸。按住 **Shift** 加速，**WASD** 手动接管。按 **Esc** 保留视角并停步。脚本只注册到当前会话。切换文件后请用启动器重开。
- 主键盘 **1–7** 依次为沿桥东行、东街、回望、西岸阶口、西码头、东岸货台、北闸。步行范围与脚本细节见 [walk/README.md](walk/README.md)。
- 要查看全部网格请双击 `Start-Detail.cmd`，它打开 `shiganshina-quay.blend`，在本次会话关闭实体视图阴影、轮廓和叠加层，使用 FXAA。完整几何、灯光和 F12 渲染设置不变。中键拖动可离开相机，Shift 加中键平移，滚轮拉近。需要辅助线时请点击视口右上角的叠加层图标。直接打开 .blend 仍使用原有视图阴影，在这台显卡上非常慢。
- G2 默认从桥心朝北。查找相机 `Cargo`、`Sluice` 或 `Return`，选中后按 Ctrl 加小键盘 0 切换到该相机。F12 使用当前场景灯光。要复现各张成片的太阳和雾，请用下方的 `render.py`。图像已经内嵌，只有需要改贴图时才解压纹理包。
- 两门之间的主街步行请保留第 03 批。本批的步行文件只常驻运河沿线。未开放建筑内部、船舱、水面、闸后与其余街巷。

## 输入与重建

在仓库根目录的 PowerShell 中运行。需要 Blender 4.5.17、系统 Python 及本项目现有 Python 工具依赖。将 `$bl` 设为 Blender 可执行文件路径，`$m4` 指向已交付的第十三版 M4，`$compact` 指向第 02 批 compact 或第 03 批目录。`$out` 和 `$repeat` 是两处不同的空目录。`$dist` 为外部压缩包目录。

输入只取 M4 的 `v13/assets/`、地块、导航、陈设和 `morning_G2` 原图与相机记录。纹理包另读 M4 的 `textures/`。紧凑版的 `plan.json` 和 `house_colliders.json` 通过 SHA-256 锁定。构建不读取前批成品场景。旧街具、地块及墙门分别沿用项目内的 M4、02、03 模块，新增内容集中在本目录。

```powershell
$q = "v14/quay"
$env:PYTHONPATH = "$(Resolve-Path v14);$(Resolve-Path v13/tools)"
$env:PYTHONUTF8 = "1"
$env:PYTHONDONTWRITEBYTECODE = "1"
ruff format --check v14
ruff check v14
python -B -m pytest -q -p no:cacheprovider v14
python -B "$q/build.py" --blender $bl --m4 $m4 --compact $compact --output $out
python -B "$q/build.py" --blender $bl --m4 $m4 --compact $compact --output $repeat --compare $out
```

`build.py` 先准备碰撞数据与车辙遮罩。`assemble.py` 对每个档位从空场景开始。`audit.py` 冷启动读取两份工程，核实桥和码头的顶点与面、八个水面单元和闸外接缝、内嵌纹理、原机位和墙顶炮。`gates.py` 使用上批同一套墙体及门洞探针。`density.py` 按实例实际档位测量。每份模型单独跑 `walk/probe.py`。比较对象为 `build_manifest.json`，不比较两个 Blender 文件的整文件字节。

## 复验和出图

建议测速时关闭其他占用显卡的任务。步行帧与离线渲染分目录记录。完整的导览和手动输入测试都需要 Windows 图形会话。要重跑几何检查，可在输出目录上加 `--verify-only`，不会写回场景。

```powershell
python -B "$q/build.py" --blender $bl --output $out --verify-only
python -B "$q/walk/run.py" $bl $out $out --input-only
python -B "$q/walk/run.py" $bl $out $out
python -B "$q/walk/verify.py" $out
python -B "$q/reopen.py" $bl $out
python -B "$q/measure.py" $bl $out
python -B "$q/measure.py" $bl $out --fast-only
$model = Join-Path $out "shiganshina-quay.blend"
& $bl -b --factory-startup --disable-autoexec $model --python-exit-code 3 -P "$q/render.py" -- "$out/shots" Cargo G2 Sluice Return East Across
& $bl -b --factory-startup --disable-autoexec $model --python-exit-code 3 -P "$q/render.py" -- "$out/shots" Chart Ferry Landing Basin --preview --percent 67 --samples 12
python -B "$q/metrics.py" --output $out
python -B "$q/gallery.py" --output $out
```

`metrics.py` 校验模型、视口与场景记录是否匹配。`walk_bench.json` 保留各帧及碰撞时间。`viewport.json` 记录精模的实体和材质预览。四张小样只用于看布局，六张正式渲染使用 CUDA 自适应采样。为便于复测，报告另列原始交付机的前台和后台打开时间，使用第十三版 `aotgen/qa/walk_load.py` 采集。

## 打包

核对新一轮实际耗时后更新本地的 `report.md`，将它放在 `$out` 下。若原样复验本次交付，可用仓库保存的报告。打包器检查完整性、许可来源、压缩包 CRC 和逐文件 SHA-256。复制工程时保留主包目录结构。

```powershell
Copy-Item -LiteralPath "$q/report.md" -Destination "$out/report.md"
python -B "$q/pack.py" --output $out --m4 $m4 --target $dist
```

生成的两个 ZIP 与总校验清单只放在本地分发目录。提交此目录的代码不会上传模型或发布版本。
