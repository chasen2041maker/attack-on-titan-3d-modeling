# 希干希纳 · 两门和主街

这是 [V14 批次表](../../v13/docs/shiganshina_rollout.md) 的第 03 批，采用第 02 批已选定的 966 栋方案。文件以米为单位。整包使用方法、范围和实测值见[第 03 批报告](report.md)。

## 看模型

解压后双击 `index.html`，选择内门纵轨炮、外门横轨炮或墙顶俯视，点照片可放大。双击 `Start-Walk.cmd`，将鼠标放进画面按 F6。数字行 7、8 分别看内、外门炮，1–6 回地面。WASD 行走、鼠标转向、Shift 快走、Esc 结束。墙头只开放固定观景点。详见[步行说明](walk/README.md)。

精模用 Blender 4.5.17 打开 `shiganshina-avenue.blend`，内嵌材质和图像。默认是便于操作的实体模式。右上角大纲里搜索 `Cannon`、`SouthBattery`、`Rampart`，选中相机对象后将鼠标移回三维视图，按 Ctrl 加小键盘 0 切换活动相机。按小键盘 0 退出取景。没有数字键盘时用“视图 → 摄像机 → 将活动物体设为摄像机”。交付图逐机位调灯和雾距，复现时用下方渲染入口。

- `WallArtillery` 下的 `Inner_Longitudinal` 和 `South_Transverse` 分别控制两处静态炮位。大纲里点眼睛控制视口，点相机控制出图。相机图标可在大纲的漏斗菜单中显示。
- `Maria` 包括两门、四面驻屯兵团盾徽、南弧和主墙。结构及检验方法见[城门说明](portals/README.md)。
- `Avenue` 是主路、扩建段沿街店面陈设、马具和门灯。`OriginalMarket` 为保留的 M4 陈设。其余住宅按所在区域收纳。
- 编辑照明时，`Daylight` 世界节点中的 `DistantHills` 只投向相机光线，山影是布景。蓝灰雾距由合成器 `DepthFade` 控制。

## 依据与推断

[动画第 1 话](https://shingeki.tv/season1/story/episode_01.php)和[漫画第 1 话](https://pocket.shonenmagazine.com/title/00101/episode/140352)是本批的故事背景。墙头造型参考[日文漫画与动画对读](https://86ma.hatenablog.com/entry/2020/11/14/202342)对 845 年字幕后镜头及漫画墙顶视角的描述，以及[读者对第一卷的整理](https://www.reddit.com/r/ShingekiNoKyojin/comments/licdoq/)。资料支持将两处轨向区分呈现，未取得官方炮位坐标或尺寸表。数量、位置、炮架、金属色、轨距及木箱属于美术推断。每组独立可关，未将后期整墙布防直接铺到 845 年的城区。

## 从空目录重建

在仓库根目录运行以下 PowerShell 命令。准备 Windows、Python 3.11 或更高版本、NumPy、Blender 4.5.17 LTS。输入为完整 M4 晨景包中的资产库、规格及导航数据，以及第 02 批 `compact` 的 `plan.json` 与 `house_colliders.json`。重建核对冻结输入的原始文件摘要，保留原始编码和换行。生成器不打开旧版整城场景。发布给浏览者的包已内置贴图，单独的原图包用于查阅来源与复用。

```powershell
$blender = "D:/Blender/blender.exe"
$m4 = "D:/AOT/M4"
$compact = "D:/AOT/study/compact"
$out = "D:/AOT/avenue"
$tool = "$PWD/v14/avenue"
python -B "$tool/build.py" --blender "$blender" --m4 "$m4" --compact "$compact" --output "$out"
python -B "$tool/build.py" --blender "$blender" --m4 "$m4" --compact "$compact" --output "D:/AOT/repeat" --compare "$out"
```

每次构建要求新的输出目录。仅重新检查已有包可用 `--blender "$blender" --output "$out" --verify-only`，重新写出检查结果。两次比对 `build_manifest.json`，覆盖网格、拓扑、UV、材质绑定、变换、引用、贴图和导航等。Blender 内部会话元数据可变，工程二进制的逐字节摘要仅用于同一份交付物的传输校验。

## 渲染和实测

正式机位使用 CUDA，墙端接头另用 CPU 出检查图。只有步行测速与按键模拟需要图形桌面。请分开运行渲染与测速，以免显卡负载干扰结果。

```powershell
$scene = "$out/shiganshina-avenue.blend"
& $blender -b --factory-startup --disable-autoexec "$scene" --python-exit-code 3 -P "$tool/render.py" -- "$out/shots" SouthBattery Cannon Rampart North South Rose Inside Reverse
& $blender -b -t 9 --factory-startup --disable-autoexec "$scene" --python-exit-code 3 -P "$tool/render.py" -- "$out/shots" WestJoint EastJoint --preview --percent 80 --samples 24 --cpu
python -B "$tool/walk/run.py" "$blender" "$out" "$out"
python -B "$tool/walk/run.py" "$blender" "$out" "$out" --input-only
python -B "$tool/metrics.py" --output "$out"
```

`bench.json` 对照 V13 预算，未测项目保留空值。明细来自 `density.json`、`walk_bench.json` 和各相机同名 JSON。使用原版报告时请保留原始测试环境说明，新机器复测后以本机 JSON 为准。

## 校验与打包

以下命令另需 pytest、Ruff、Playwright 及 Chromium。打包器在目标目录写入主包、原图包和校验和。生成前先确认目标目录中没有要保留的同名交付包。

```powershell
$env:PYTHONPATH = "$PWD/v14;$PWD/v13/tools"
python -B -m pytest -p no:cacheprovider -q v14
ruff check v14
ruff format --check v14
python -B "$tool/gallery/build.py" --output "$out"
python -B "$tool/gallery/verify.py" --output "$out"
python -B "$tool/pack.py" --output "$out" --m4 "$m4" --target "D:/AOT/dist"
```
