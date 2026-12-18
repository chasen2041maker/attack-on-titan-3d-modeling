"""将晨景、预览脚本和所需外链按相对路径复制到新石桥目录，逐文件复核。"""

import hashlib
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
START = ("Start-Bridge.cmd", "Start-Original.cmd", "start.py")
FILES = ("shiganshina-m4.blend", "navigation.json", "build_manifest.json", "spec.json")
FOLDERS = ("v13", "textures", "walk")


def _copy(src, dst):
    dst.parent.mkdir(exist_ok=True, parents=True)
    shutil.copy2(src, dst)
    if (
        hashlib.sha256(src.read_bytes()).digest()
        != hashlib.sha256(dst.read_bytes()).digest()
    ):
        raise IOError(f"复制不完整 {src.name}")


def assemble(source, target):
    """只接受独立新目录与完整 M4 源。缺文件、外链目录为空或复制校验失败时中止。"""
    if source == target or source in target.parents or target in source.parents:
        raise ValueError("石桥和 M4 目录须相互独立")
    for name in START:
        _copy(HERE / name, target / name)
    for name in FILES:
        _copy(source / name, target / "sample" / name)
    for folder in FOLDERS:
        entries = [
            x
            for x in (source / folder).rglob("*")
            if x.is_file()
            and "__pycache__" not in x.parts
            and x.suffix != ".blend1"
            and x.relative_to(source).as_posix() != "walk/README.md"
        ]
        if not entries:
            raise FileNotFoundError(f"外链源为空 {folder}")
        for src in entries:
            _copy(src, target / "sample" / src.relative_to(source))


if __name__ == "__main__":
    assemble(*(Path(p).resolve() for p in sys.argv[1:]))
