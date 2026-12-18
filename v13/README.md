# 希干希纳 · 第十三版

当前节点为 **M0 契约与选址，等待用户确认**。[查看报告](docs/reports/M0.md) · [选址](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m0/site.png) · [实景和色板](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m0/art_board.png) · [离线审阅包](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m0/shiganshina-v13-m0.zip)

- [契约](docs/contracts.md)规定规格、资产、插槽、材质、碰撞和单元的接口。[决策记录](docs/decisions.md)区分设定、实测与提案。
- [美术圣经](docs/art_bible.md)记录参考来源、光照、风化和验收方式。[镜头清单](docs/golden.md)列出六个新镜头和五个旧机位。
- 只开放 `spec` 阶段。当前没有新建筑、场景文件、场景测速或同机位对比渲染。后续阶段由[任务书](../docs/v13_codex_brief.md)逐项控制。

## 本地复核

在仓库根目录运行。测试环境为 Python 3.13、jsonschema 4.26.0、pytest 8.4.2、Ruff 0.15.21。使用本机 Python 的 jsonschema 做离线 Draft 2020-12 校验。Blender 入口也调用 PATH 上的系统 Python，保持 Blender 自带环境原样。

```powershell
python -m pytest -q v13/tools/aotgen/tests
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
