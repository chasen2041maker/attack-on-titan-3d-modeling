"""命令行生成对比图。两个参数依次为 M4 和已经含左侧重渲图的对比目录。"""

import argparse

from .publish import publish


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    parser.add_argument("comparison")
    args = parser.parse_args()
    publish(args.project, args.comparison)


if __name__ == "__main__":
    main()
