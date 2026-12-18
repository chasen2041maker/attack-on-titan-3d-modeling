# 全城步行与复测

第 07 批和第 08 批使用相同的交互脚本。Windows 上把整包解压，双击 `Start-Walk.cmd`。脚本需要 Blender 4.5.17 LTS，可通过环境变量 `BLENDER_EXE` 指向本机可执行文件。直接打开场景不会注册快捷键。

## 走进街区

把鼠标移到画面里按 **F6**。鼠标转头，WASD 行走，按住 Shift 快走。Esc 或右键交还鼠标。按 P 开始当前书签所在区域的导览。再次按 P 或 WASD 可随时接管。十间室内的导览沿西集街逐一进屋，每间停下回望街口，再出门走向下一户。

| 主键盘 | 室外书签 | 按住 Shift 同时按数字 |
| --- | --- | --- |
| 1 | 主街 | 麦香面包铺 |
| 2 | 石桥 | 染布商行 |
| 3 | 小巷 | 陶器行 |
| 4 | 广场 | 书纸铺 |
| 5 | 内门 | 街坊人家 |
| 6 | 南门 | 商人宅邸 |
| 7 | 木轮作坊 | 渔家小院 |
| 8 | 墙根后院 | 木工作坊 |
| 9 | 西码头 | 铜匠工房 |
| 0 | 北水闸 | 西街货仓 |

F7 查看屋脊上方的街景，F8 看城区全景。高处不提供悬空行走，按任意数字即可回到地面，直接按 WASD 从主街继续。

步行档保持材质色实体预览，按移动方向预取邻近格，停下约 0.35 秒后更新附近细节。双击 `Start-Detail.cmd` 可直接看精模。两档独立保留，按键只在步行档生效。步行覆盖街面、石桥、开放的岸边和十间室内，未开放屋顶、其他住宅内部和水域。

## 复测说明

在仓库根目录以 PowerShell 运行。`$env:BLENDER_EXE`、`$env:CITY_FOLDER` 需指向本机 Blender 与已解压项目。输入测试和走测会另启图形窗口，各组使用独立输出目录。

```powershell
$walk = "$PWD/v14/city/walk"
$folder = $env:CITY_FOLDER
$blender = $env:BLENDER_EXE
$review = "$folder/review"
New-Item -ItemType Directory -Force -Path $review | Out-Null
foreach ($kind in @("walk","city")) {
    & $blender -b --factory-startup --disable-autoexec "$folder/shiganshina-$kind.blend" --python-exit-code 3 -P "$walk/probe.py" -- $folder "$review/walk_probe_$kind.json"
    if ($LASTEXITCODE) { throw "几何检查失败 $kind" }
}
python -B "$walk/run.py" $blender $folder $review --input-only
python -B "$walk/run.py" $blender $folder "$review/medium" --smoke --all-medium
python -B "$walk/run.py" $blender $folder "$review/mixed" --smoke
python -B "$walk/run.py" $blender $folder $review
python -B "$walk/verify.py" $folder $review
```

- **压力短测** 使用同一段约 110 米的街道，先正向穿过三条纵向格线，原路返回后再重复通过，另测集市四格交点与桥头折返。全中档对照保留同一路径。第 07 批可将短测与两份探针和按键报告放在一起校核。
- **完整走测** 依次走样板、两门、东岸、西翼和十户，每段均记录正向首次经过和反向回程，再测两处折返。只有进程启动是冷启动，后续各段沿用同一窗口和已加载资源。第 08 批校核要求完整走测。
- **帧时** 包含导航位移、碰撞、分档、视层更新、绘制和同步读回一个像素。跨格与切档帧还会另做全图读回和楼号核对，这部分诊断时间单列在测量范围外。机位统计保留首次到达帧及预热后的 13 个观察角度。均为 1280 × 720 实体视图。
- **支撑与碰撞** 按不同路线复用一份可见几何体的空间索引，记录中线与路侧落脚高度、身体占用、门洞净距、桥栏和台阶。动态切档首帧另核对前后两处落脚点、楼号与图像非空。采样无法证明未经过的每个位置都可达。
