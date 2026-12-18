"""生成 M4 地籍图和构件尺寸表。仅依赖地块清单，无须等渲染结束。"""

from pathlib import Path
import sys

from . import block_review


def make(out):
    """为已组装的独立 M4 目录生成离线页，其他里程碑拒绝写入。"""
    if "第十二版" in out.parts or out.is_relative_to(block_review.HERE.parents[3]):
        raise ValueError("输出目录必须独立于旧工程和仓库")
    if block_review._read(out, "build_manifest")["milestone"] != "M4":
        raise ValueError("需要 M4 清单")
    block_review.make_map(out, "M4")
    block_review.dimensions(out)


if __name__ == "__main__":
    make(Path(sys.argv[1]).resolve(strict=True))
