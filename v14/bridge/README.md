# 石桥桥头试验

本次测量结果、限制和可走范围见 [report.md](report.md)。用户要看桥头时，解压第十四版整包后运行其中的 `bridge/Start-Bridge.cmd`。源码目录不含模型和外链。

以下命令均在仓库根目录运行。`$m4` 需指向完整解压的 M4 晨景包，包含主文件、导航、外链、贴图和步行工具。`$output` 须是新目录。不要把两个目录互相嵌套。不要同时运行其他渲染。

```powershell
python v14/bridge/run.py $blender $m4 $output
```

Windows 采用 Blender 4.5.17 LTS 前台窗口隐藏运行，需有可用的桌面和 GPU。脚本只读 M4，在新输出下复制便携版并从独立进程运行 13 次试验。每次超时 420 秒，任一步失败则停止，已有文件可用于排查。原档和双采样各 3 次，单项隔离、混合档、单采样混合档、跨格路测、独立副本采集各 1 次，两个启动入口各 1 次。首轮、再次测量、独立启动分别报告。`report.md` 是这台机器的实测记录，不会自动覆盖复测结果。

只想准备可走便携副本时，执行以下命令，再从新目录启动。

```powershell
python v14/bridge/package.py $m4 $output
```

只验证已有跑分和连续帧时，执行以下命令。第一条会从本次实测 JSON 和独立副本重新汇总 `results.json`。第二条只在临时目录使用构造的试验数据，不访问 GPU。

```powershell
python v14/bridge/results.py $output
python -m pytest -q -p no:cacheprovider v14/bridge/test_results.py
```
