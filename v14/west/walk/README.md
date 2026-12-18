# 第十四版第 05 批 · 西城步行

## 开始

把整包解压到同一文件夹。Windows 下双击 `Start-Walk.cmd`，等南门街景出现。将鼠标移入画面，按 **F6** 开始。若启动器找不到 Blender，在系统中把 `BLENDER_EXE` 设为 Blender 4.5.17 LTS 的 `blender.exe` 完整路径。

| 操作 | 效果 |
| --- | --- |
| 鼠标、W A S D | 转头和走动 |
| 按住 Shift | 快走，导览中也能加速 |
| P | 从南门出发，绕西城一圈。再次按 P 或 WASD 在当前位置接管 |
| 主键盘 1 到 7 | 依次看南门、运输街、木轮作坊、染坊、后院、西侧住宅和内门 |
| Esc、右键或 F6 | 停步并交还鼠标。下次按 F6 可从脚下继续 |

路线长约 **1,366 米**，正常速度约 9 分 17 秒。途中经过西墙弯道与集市，经内门回到主街，再从南门折返起点。视线会短暂转向沿街的四处生活场景和市场。楼内、道具区、其他路网没有开放。离开步行模式后可以在三维窗口自由查看，若未处在可步行的地面上，再次进入时会回到南门。

`Start-Detail.cmd` 用来查看完整精模。两个入口默认都使用材质色实体显示，关闭视口阴影和凹凸增强。实体显示省略了最终渲染的光影与贴图。直接打开 `.blend` 文件不会载入本包的步行快捷键。

## 开发复测

以下 PowerShell 命令在仓库根目录运行。`$env:BLENDER_EXE` 和 `$env:WEST_FOLDER` 分别指向 Blender 及本批已构建的场景目录。独立报告目录需可写。前台走测会启动自己的 Blender 进程并占用显卡。

```powershell
$env:PYTHONPATH = "$PWD/v14;$PWD/v13/tools"
$walk = "$PWD/v14/west/walk"
$folder = $env:WEST_FOLDER
$review = "$folder/walk-review"
New-Item -ItemType Directory -Force -Path $review | Out-Null
python -B -m pytest -q -p no:cacheprovider $walk
foreach ($mode in @("walk", "west")) {
    & $env:BLENDER_EXE -b --factory-startup --disable-autoexec "$folder/shiganshina-$mode.blend" --python-exit-code 3 -P "$walk/probe.py" -- $folder "$review/walk_probe_$mode.json"
    if ($LASTEXITCODE) { throw "几何复测失败 $mode" }
}
python -B "$walk/run.py" $env:BLENDER_EXE $folder $review --input-only
python -B "$walk/run.py" $env:BLENDER_EXE $folder $review
python -B "$walk/verify.py" $folder $review
```

- 生成器复用冻结地块、街道和陈设轮廓，向交付包复制导航代码及 `walk/west.json`。无需额外安装 Blender 插件。
- 几何探针在两份场景上分别采样。中线间隔至多 10 厘米，侧向网格间距 40 厘米。检查脚下落差、人体占用、两门洞与西墙净距、四格交点，并记录异常坐标。离散采样只能覆盖检查过的位置。
- 步行档的几何体常驻。每格边长 50 米，进入新格仅更新邻域内的碰撞数据。计时记录正反向各 32 次跨格和集市路口 6 次折返穿越，包含 4 次斜穿。计时采用 1280 × 720 的实体视图，材质预览与最终渲染不在该计时范围内。
- 校验器核对模型与关键脚本的散列、七个视点的截图与位置、导览和手动接管事件、跨格次数与几何探针结果。性能预算另按路线图逐项比较。
