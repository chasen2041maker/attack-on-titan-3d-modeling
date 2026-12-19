"""从脚本位置定位工程包，避免使用全局 Python 环境。"""

from pathlib import Path
import sys


def entry():
    root = Path(__file__).resolve().parents[2]
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(root / "v15"), str(root / "v13/tools")]
    from exchange.run import main

    main()


if __name__ == "__main__":
    entry()
