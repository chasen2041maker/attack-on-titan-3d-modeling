# V15 只读复核

使用 Blender 4.5.17 LTS，先在仓库根目录设置绝对路径。$Blender 是可执行文件，$Folder 是完整工程目录，$Check 是单独的结果目录。保留工程同级的 `assets.json`、`layout-{档位}.json` 与 `land-{档位}.json`。关闭自动执行，命令只向结果路径写 JSON，失败以非零状态退出。

```powershell
New-Item -ItemType Directory -Force -Path $Check | Out-Null
foreach ($mode in 'city','walk') {
    & $Blender -b --factory-startup --disable-autoexec "$Folder/shiganshina-$mode.blend" --python-exit-code 3 -P "v15/checks/inspect_scene.py" -- $Folder "$Check/$mode.json"
    if ($LASTEXITCODE) { throw "检查失败 $mode" }
}
```

对另一次同种子、同版本、同配置的干净构建，切换工程和结果路径后重复执行。分别比较两次的 city 与两次的 walk，不跨档比较。两份输出的 `scene_sha256` 应一致。差异可以追到几何、材质、图像、变换、相机、节点和落点的各自摘要。对象、数据块、点位及节点链接按稳定键排序，摘要不含绝对目录、保存字节、时间戳或内存地址。网格内部的顶点和面索引仍用于资产查询，属于拓扑的一部分。

- 精模依次引用 `fields-city.blend` 和 `scenery.blend`。步行档使用单个 `fields-walk.blend`，已包含轻量原型。检查的是当前工程实际加载的网格。
- 同时核对 966 栋楼号的可见和渲染覆盖、50 米墙高、内外门和徽章，核对新增机位与唯一的丘顶老栎原型。以 AS_ancient 的原型、档位、位置和实例数识别老栎。
- `landscape.instances` 含普通实例与几何节点实例，`gn_points` 是节点实例对应点数，已和实际求值数量核对。点网格没有面，单独检查其原型绑定、位置及方向。郊外面网格须包含 UV0、UV1。旧城区的 CloudFlag 是单 UV 云影辅助面。
- `geometry.triangles` 按网格去重。郊外散布的 `expanded_asset_triangles` 仅按原型和使用次数计算，不含地形与城区。检查不评判构图、相机美感、碰撞体验或帧率。

## 两次独立构建的归档校验

将上面命令的结果路径改为 `"$Folder/check-$mode.json"`，在两份独立构建中分别执行检查与路线探测。确认每个工程根目录都有 `check-city.json`、`check-walk.json` 和 `probe.json` 后，设置 `$First`、`$Second` 分别指向这两个目录。

```powershell
python -B v15/checks/compare_builds.py "$First" "$Second"
if ($LASTEXITCODE) { throw "构建校验失败" }
```

结果写入第一目录的 `comparison.json`。匹配输出 `MATCH`。两份有效报告有差异时记录 `MISMATCH`，输入缺失或校验不通过时记录 `INVALID`，两种失败均以非零状态退出。比较器重算检查报告摘要，核对两档场景、原型三角面、地块、落点、郊野镜头、步行配置和 12 条路线的双向探测指标，并对 `walk/relief.bin` 重算摘要。比较只依赖稳定记录，不记录两次构建的本地目录或运行时间。

该命令只检查五份发布工程文件存在且非空。修改过工程时，必须先重新执行 Blender 检查，再比较对应的摘要。单元测试可使用 `python -B -m pytest -q -p no:cacheprovider v15/checks`。
