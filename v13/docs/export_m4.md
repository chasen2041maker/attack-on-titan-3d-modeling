# M4　UE 静态资产导出试跑

本轮输出一个橱窗开间、一栋组合楼和一只木桶。FBX 经 Blender 4.5.17 LTS 写出，二进制解析和另起空场景回读均已完成。UE5 编辑器中的实际导入和着色重建留待后续验证。

## 复现

先按[第十三版说明](../README.md)生成样板的资产、地块与本地贴图。下列 PowerShell 命令中的 `$bl` 为指定 Blender 可执行文件路径，`$repo` 为仓库根目录，`$d` 为 M4 成品根目录。主机 PATH 需要可运行 NumPy 与 Pillow 的 `python`。不需要设置 `PYTHONPATH`、切换目录或联网。

```powershell
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P "$repo/v13/tools/aotgen/export/trial.py" -- "$d"
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P "$repo/v13/tools/aotgen/export/tests/blender_export.py" -- "$d"
```

第一条命令读取 `lots.json`、`spec.json`、`v13/assets/materials/*.json` 和 `textures/`。纹理许可与源文件摘要按仓库中的下载清单校验。由现有生成器重新构造三个样品，无需打开街区工程。先在临时目录完成校验，通过后交付 `ue/`。重复执行会逐文件比对，内容不同即失败，保留原目录。第二条命令重开导出的 FBX，另在内存中注入错误，不写工程或导出物。

从发布附件 `ue-v13-m4.zip` 完整解压即可独立取得 `ue/`。根目录中的 `report.md` 给出回读结果，`ue_manifest.json` 记录所有样品、单位、版本、材质、通道、贴图许可与校验值。

## 交接边界

| 样品 | 三角面 LOD0 / 1 / 2 | 凸碰撞 | 做法 |
|---|---:|---:|---|
| `KB_ShopWindow_A` | 1,234 / 132 / 36 | 4 | 用沿街商铺套件重建净开间 2.4 m、安装宽度 2.5 m 的标准窗。窗台、两侧立柱、窗头分别阻挡，保留窗洞 |
| `SM_ShopHouse_H010` | 15,767 / 2,480 / 296 | 2 | 依据主街 H010 的真实地块、原型与立面签名重建三层楼主体。屋顶和底部各有凸包。入口是关闭的木门。后院、邻墙和独立陈设不随楼导出 |
| `PR_Barrel_A` | 2,264 / 204 / 44 | 1 | 使用街区同一套箍铁酒桶生成器。简化碰撞为十二棱柱。木桶最高点 0.9115 m，文件内为 91.15 cm |

每件样品一个 FBX 7400 文件。静态文档按写入顺序分配稳定 ID，固定文件头时间，只在导出时进行米到厘米换算。二进制中 `UnitScaleFactor` 为 1，Z 轴向上，局部 +Y 朝外。空对象的 `LodGroup` 属性关联三个有序子节点。独立凸包按 `UCX_<LOD0网格名>_<序号>` 与基础网格配对。命名及后续导入可对照 [Epic 静态网格管线](https://dev.epicgames.com/documentation/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine) 与 [LOD 导入设置](https://dev.epicgames.com/documentation/unreal-engine/importing-static-mesh-lods-using-fbx-in-unreal-engine)。

- 保留导入比例 1、三档 LOD、自定义碰撞及顶点色。UV0 已包含基础材质的重复倍率和木纹旋转。UV1 按投影面积分配独立岛，边距为建议分辨率下单侧 2 px，预备作为光照坐标。
- FBX 记录材质槽。按清单的相对路径另接 16 种材质与 34 张 PNG。BaseColor 使用 sRGB。切线法线已在导出时转换为 DirectX，不应再次翻转绿色。ORM 分别存遮蔽、粗糙度、金属度。法线和 ORM 使用非颜色数据。亚麻保留 2048 × 2052，其他为 2048 × 2048。
- `Wear` 线性顶点色的 RGB 分别保存局部遮蔽、曲率和滴水烘焙值。基础图层使用街区的色稿、扫描纹理和粗糙度参数，复杂窗玻璃、瓦缝增强层、视差与大气效果不随 FBX 自动连接。导入后需按材质类型设置引擎着色。
- 两个独立目录的 39 个成品文件逐字节相同。最大二进制顶点分量误差为 0.00004768 cm，最大回读包围盒分量误差为 0.000000477 m。三档逐三角形检查 UV，未发现退化、UV1 越界或相交。中档密度约 269–271 px/m，略高于 256 目标。三个样品分别进行了 LOD 错序、遗漏碰撞体、坐标错误、UV1 越界和破损凸包五项反例测试。
