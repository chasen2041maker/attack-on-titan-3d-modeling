# 希干希纳 · 第十三版

**M5 全城推广计划，等待用户决定**　[图解与历次原片](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m5/shiganshina-v13-m5.zip) · [分批计划和估算](docs/shiganshina_rollout.md) · [M5 报告](docs/reports/M5.md)

解压后打开 `M5/index.html`，在分区图查看保留范围和拟扩建方向，再试算不同地块尺寸。M5 没有新场景，体验现有街区请下方选 M4 主包。近期阶段由用户自己查看，三墙全图生成前暂停，由用户请 Claude 按[复核单](docs/pre_world_review.md)独立验收。

**M4 内门街区生活与同机位对照已确认**　[下载完整工程](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m4/shiganshina-v13-m4.zip) · [制作与实测](docs/reports/M4.md) · [UE 样品](docs/export_m4.md) · [全部下载项](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/tag/v13-m4)

1. **先看画面。** 解压主包，保留同级的 `M4/` 和 `对比/`。用浏览器打开 `对比/compare.html`，拖动竖线比较五组新旧画面。切到“新版图集”查看六张晨光原片。页面支持离线使用，`M4/map.html` 可按楼号定位 120 栋建筑。
2. **走进街区。** 在 Windows 安装 Blender 4.5.17 LTS，双击 `M4/Start-Walk.cmd`，傍晚用 `Start-Walk-Evening.cmd`。鼠标放到三维视口，按 F6 开始。WASD 移动，鼠标转向，Shift 快走，1–4 跳到主街、石桥、背巷和集市。Esc 停下。顶栏的“旧机位”能切回原镜头，窄窗口可按 N 打开“街区”面板。
3. **看近景。** 行走先用中档实体视图，停步切到“精”看完整几何。Z 菜单的“渲染”显示实际灯光，F12 渲染所选相机。直接打开 `shiganshina-m4.blend` 或 `shiganshina-m4-evening.blend` 也可编辑。贴图、外链库已在整包内。只在重建时才需要独立贴图镜像，FBX 试验包另下。

## 从样板到全图

第十三版的制作范围固定为希干希纳内门附近 200 × 200 m。[任务书第 11 节](../docs/v13_codex_brief.md)列出六个里程碑，完成一项后等待用户确认。

| 里程碑 | 主要内容 | 状态 |
|---|---|---|
| [M0](docs/reports/M0.md) | 对照旧图选址，确定比例、画风和机位 | 已确认 |
| [M1](docs/reports/M1.md) | 一栋三层店宅，检查门窗、木梁、屋顶和人体尺度 | 已确认 |
| [M2](docs/reports/M2.md) | 整个样板的白模、城墙、街巷、运河和步行 | 已确认 |
| [M3](docs/reports/M3.md) | 风化材质、晨昏光照、大气、内门双玫瑰 | 已确认 |
| [M4](docs/reports/M4.md) | 街区生活细节、同机位对照、漫游测速和 FBX 样品 | 已确认方向，材质预览超预算 |
| [M5](docs/reports/M5.md) | 保留样板，列出全城推广方案与工作量，安排全图生成前的独立验收 | 待确认 |

全区实施需用户另行批准。[技术评估第 10 节](../docs/aot_v12_technical_audit.md)给出的后续建议为 V14 希干希纳全城、V15 自然环境与村落、V16a 巨人、V16 实时漫游试验、V17 其他城区和三墙全境、V18 打包发布。这些版本的范围与排期尚未确定。

**M3 内门街区材质与光照已确认**　[下载完整工程](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m3/shiganshina-v13-m3.zip) · [图集与实测](docs/reports/M3.md) · [材质来源](docs/materials_m3.md) · [双玫瑰特写](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m3/morning_Garrison.png)

1. **先看正式图。** 完整解压，用浏览器打开 `M3/index.html`，可断网使用。按 1–6 选机位，7 看双玫瑰。选择滑动对照，在同一构图内比较晨光和夕照。点图放大，材质板可在原片尺寸下看木纹、窗内陈设、水位线和陶瓦。
2. **进入街区。** 安装 Blender 4.5.17 LTS。在 Windows 下双击 `Start-Walk.cmd` 看清晨，或 `Start-Walk-Evening.cmd` 看傍晚。鼠标放在视口上按 F6，用 WASD 和鼠标移动，Esc 退出步行。行走中的 1–4 跳转到四个地面位置。停止后可在视口顶栏点“双玫瑰”。
3. **看材质和光。** 默认中档实体模式只显示材质底色，两份工程看起来相同。Z 菜单的“材质预览”使用工作室光，玻璃显示为带亚麻视差的不透明窗面。停步后按 Z 选择“渲染”查看真实透光与场景灯光，F12 渲染当前选定的相机，包含高度雾和调色。走动不会移动相机。用 `shiganshina-m3.blend` 或 `shiganshina-m3-evening.blend` 可直接检查模型，需保留整包相对路径。

M3 保留 M2 的 120 栋建筑和街道，生活道具、炊烟和 v12 同机位对比见 M4。

**M2 内门白模街区已确认**　[下载白模](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m2/shiganshina-v13-m2.zip) · [七张图和制作报告](docs/reports/M2.md) · [步行说明](tools/aotgen/walk/README.md)

本轮看 200 × 200 米的街区布局和比例。解压后打开 `index.html`，可切换六个机位、量测图和地块地图。输入楼号即可查看用途和尺寸。白模通过浅色材质区分木构、墙身和水面，正式贴图安排在 M3。

**在 Windows 上步行**　安装 Blender 4.5.17 LTS 后双击 `Start-Walk.cmd`。鼠标移到 3D 视口，按 F6 开始。WASD 移动，鼠标转向，Shift 快走，数字键 1 至 4 切换主街、石桥、背巷和集市，Esc 退出步行。直接打开 `shiganshina-m2.blend` 可检查模型和相机。主文件引用同一包里的 48 个资产库，请保留全部子目录。

**M1 单栋立面打样已确认**　[完整工程和四张图](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m1/shiganshina-v13-m1.zip) · [制作报告](docs/reports/M1.md) · [材质和来源](docs/materials_m1.md)

完整解压后打开 `index.html`，点图可放大。用 Blender 4.5.17 LTS 打开同级的 `apothecary.blend`。请把 `v13/` 和 `textures/` 连同主文件一起保留。打开已有工程无需安装 Python 或运行脚本。默认显示实体颜色。鼠标中键旋转，滚轮缩放，Shift 加中键平移，小键盘 0 切换相机，F12 渲染。

首层为药剂铺，上面两层为住宅。橱窗后有实物布景。远处树线用作摄影背景。本节点只看单栋，尚无街区漫游。

**M0 契约与选址已确认**　[报告](docs/reports/M0.md) · [选址](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m0/site.png) · [实景和色板](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m0/art_board.png) · [离线审阅包](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m0/shiganshina-v13-m0.zip)

- [契约](docs/contracts.md)规定规格、资产、插槽、材质、碰撞和单元的接口。[决策记录](docs/decisions.md)区分设定、实测与提案。
- [美术圣经](docs/art_bible.md)记录参考来源、光照、风化和验收方式。[镜头清单](docs/golden.md)列出六个新镜头和五个旧机位。
- [任务书](../docs/v13_codex_brief.md)列出了各阶段的交付范围。样板街区与单栋打样使用独立目录。

## 重建 M4 内门街区

从仓库根目录启动 PowerShell。将 `$bl` 设为 Blender 4.5.17 LTS 的程序路径，系统 Python 依赖见下方说明。在仓库外准备两个新的构建目录，把 [M4 贴图镜像](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m4/textures-v13.zip) 分别解压，确认各自包含 `textures/`。在线重建可省去镜像并去掉 `--offline`。生成器从空文件开始，无需加载任何旧工程。

```powershell
$repo = (Get-Location).Path
$root = Join-Path (Split-Path -Parent $repo) "m4-rebuild"
$d = Join-Path $root "M4"
$second = Join-Path $root "second"
$base = @("-b","--factory-startup","--disable-autoexec","--python-exit-code","2")
$task = @("-P","v13/build.py","--","--target","sample_block","--milestone","M4","--seed","845","--offline")
& $bl @base @task --out $d --stage build
& $bl @base @task --out $second --stage build
& $bl @base -P v13/tools/aotgen/qa/verify_life.py -- $d $second
& $bl @base @task --out $d --stage render
```

默认渲染六个新机位和五个原机位的晨间帧。需 CUDA。每帧附独立参数和文件摘要。补拍可在 `render` 阶段加 `--shots G1 v12_ref_10`，试拍傍晚可加 `--preset evening`。独立重排陈设按 `--stage dress`、`--stage assemble`、`--stage render` 顺序执行。改动后重新测速和打包。完整流程 `--stage all` 若找不到旧版帧，会报告对比页待生成，旧工程始终由独立流程读取。

### 重拍旧版并生成对照

也可直接从主包提取 `对比/` 中的五对 `v12_ref_*.png`、`v12_ref_*.json` 放到 `$root/对比/`，跳过下面的临时复制和旧版渲染。重拍需要已有 Git LFS 实体文件。请使用新目录，避免覆盖已有素材。原版只从临时副本读取，脚本检查源 SHA-256、程序版本、渲染设置和相机，绝不保存副本。对照工具另读仓库的 `景点/10.png` 和 `景点/20.png`。

```powershell
$scratch = New-Item -ItemType Directory -Path (Join-Path $root "scratch") -ErrorAction Stop
$copy = Join-Path $scratch.FullName "v12_city_copy.blend"
Copy-Item -LiteralPath "models/shiganshina-walk-v12.blend" -Destination $copy
& $bl -b --disable-autoexec $copy --python-exit-code 2 -P v13/tools/aotgen/qa/compare/legacy.py -- "$root/对比" "$root/raw"
```

```powershell
& $bl @base @task --out $d --stage report
& $bl @base -P v13/tools/aotgen/export/trial.py -- $d
& $bl @base -P v13/tools/aotgen/export/tests/blender_export.py -- $d
```

`report` 需要可用的 Windows 图形桌面。它依次启动独立 Blender 进程，记录加载时间、视口、步行与全部镜头的耗时，再制作对照页。发布前按本次实测在 `$d/M4.md` 写好本次报告。使用下方命令将主工程、贴图镜像、UE 样品放进空下载目录。源码的 [M4 报告](docs/reports/M4.md) 记录本次交付所用硬件和测量结果。

```powershell
Push-Location v13/tools
python -B -m aotgen.qa.release_life "$d" "$root/对比" "$root/downloads"
Pop-Location
```

## 重建 M3 晨昏街区

在仓库根目录运行。将 `$bl` 设为 Blender 4.5.17 LTS 的程序路径。系统 Python 与 Chromium 的准备方法见下方单栋说明。默认按清单校验和下载素材，离线构建时将 [M3 贴图镜像](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m3/textures-v13.zip) 分别解压至两个新目录中，使每个目录包含 `textures/`，并在第一和第二条命令末尾加 `--offline`。请保留第十二版与此前里程碑目录。

```powershell
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/build.py -- --target sample_block --milestone M3 --seed 845 --out ../m3-rebuild
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/build.py -- --target sample_block --milestone M3 --stage build --seed 845 --out ../m3-second
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/tools/aotgen/qa/verify_day.py -- ../m3-rebuild ../m3-second
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/tools/aotgen/qa/texels.py -- ../m3-rebuild ../m3-density.json
Push-Location v13/tools
python -B -m aotgen.qa.release_day ../../../m3-rebuild ../../../m3-downloads
Pop-Location
```

第一条为完整流程，也可以在相同目录依次执行 `--stage build`、`--stage render`、`--stage report`。仅重新拍摄部分画面可加 `--stage render --preset evening --shots G1 Garrison`，其中 `--preset` 可选 `morning`、`evening`、`both`。查看页和打包都要有 14 张原片及其匹配的 JSON。完整流程需 CUDA 与可用的 Windows 图形桌面。加 `--export-layer` 可在独立目录重建关闭增强层的材质。打包命令只接受空目标目录，生成整包及独立贴图镜像。

## 重建 M2 内门白模

在仓库根目录运行。将 `$bl` 设为 Blender 4.5.17 LTS 的程序路径。系统 Python 需装好下文的 jsonschema 与 Playwright，并准备 Chromium。白模无需下载贴图。完整构建会用 CUDA 出图，随后在独立进程中测试加载和 GPU 绘制，需有可用的 Windows 图形桌面。仅检查几何和工程时可加 `--stage build`。

```powershell
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/build.py -- --target sample_block --milestone M2 --seed 845 --out ../m2-rebuild
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/build.py -- --target sample_block --milestone M2 --stage build --seed 845 --out ../m2-second
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/tools/aotgen/qa/verify_block.py -- ../m2-rebuild ../m2-second
```

第一步的 `all` 也可分开执行 `build`、`render`、`report`。在 `render` 末尾加 `--shots G1 G3` 可重拍指定镜头。整套审阅页需要 G1–G6 和 Measure 的原片及记录。第三条命令比较两份清单和导航数据，重开第一份工程，核验外链、网格与变换，再重走固定路线。

## 重建单栋

从仓库根目录运行，设置 `$bl` 为 Blender 4.5.17 LTS 可执行文件路径。系统 Python 环境见下文，另用 NumPy 2.5.0 生成风化遮罩。量测标注用 Playwright 1.61.0 和 Chromium，需在系统 Python 中准备好并执行 `python -m playwright install chromium`。生成器使用全新空场景。选择新的输出目录，避免覆盖已交付文件。

```powershell
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/build.py -- --target facade --stage all --seed 845 --out ../m1-rebuild
```

默认按清单下载和校验素材。可预先把 [textures-v13.zip](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m1/textures-v13.zip) 解压至输出目录，使其包含 `textures/`，然后在命令末尾加 `--offline`。完整工程已含贴图。默认 CUDA，需用 CPU 时加 `--cpu`。

| `--stage` | 作用 |
|---|---|
| `assets` | 生成链接库并检查装配，保留库 |
| `assemble` | 复用同种子库，校验并保存主文件 |
| `build` | 生成库、清单和工程，跳过渲染 |
| `render` | 复用库出图，可用 `--shots roof` 单独重拍 |
| `report` | 按当前机位核对现有图和记录，更新测量报告及完整图集 |
| `all` | 生成工程、渲染、量测和图集 |

用两个独立输出目录核查重建和迁移。第二份只需运行 `--stage build`。下列命令会重开第一份，检查相对路径、图像解码并比较两份清单和重开后的场景。

```powershell
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/tools/aotgen/qa/verify_facade.py -- ../m1-rebuild ../m1-second
```

## 本地复核

在仓库根目录运行。测试环境为 Python 3.13、jsonschema 4.26.0、pytest 8.4.2、Ruff 0.15.21。使用本机 Python 的 jsonschema 做离线 Draft 2020-12 校验。Blender 入口也调用 PATH 上的系统 Python，保持 Blender 自带环境原样。

```powershell
python -m pytest -q v13/tools/aotgen
ruff format --check v13
ruff check v13
python v13/build.py --stage spec --target sample_block --seed 845 --out ../m0-check --plan 景点/plan.png
```

等效的 Blender 调用如下。将 `$bl` 指向指定的 4.5.17 LTS 可执行文件。

```powershell
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/build.py -- --target sample_block --stage spec --seed 845 --out ../m0-check
```

两种入口均只读取文本规格，输出 `build_manifest.json`、`bench.json` 和 `bench.md`。后两份只列预算和待测标记。可选 `--plan` 使用旧版原始 PNG 底图，额外输出自包含的 `site.html`。本版选址图按已核对的镜头与路网标注，调整选址后须重审文字和指引线。可用 `--spec` 指定另一份规格目录做参数试验，校验仍遵循本版契约。脚本不读旧工程。

[一次性提取器](tools/aotgen/qa/extract_v12.py)留作测量记录，不属于构建流程。原位参数与 42 台框外相机已存入 [golden.json](spec/cameras/golden.json)，无需再次运行。
