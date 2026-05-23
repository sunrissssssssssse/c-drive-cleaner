from __future__ import annotations

import argparse
import sys

from c_drive_cleaner import __version__
from c_drive_cleaner.scanner import DiskScanner
from c_drive_cleaner.utils import format_bytes


def gui_main() -> int:
    try:
        from c_drive_cleaner.ui.app import main
    except SystemExit:
        from c_drive_cleaner.ui.tk_app import main
    return main()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="C盘清理助手")
    parser.add_argument("--version", action="store_true", help="显示版本号")
    parser.add_argument("--scan-once", action="store_true", help="执行一次扫描并在命令行输出摘要")
    args = parser.parse_args(argv)

    if args.version:
        print(f"C盘清理助手 {__version__}")
        return 0

    if args.scan_once:
        result = DiskScanner("C:/").scan(include_large_files=False)
        print(f"扫描项：{len(result.items)}")
        print(f"C盘剩余：{format_bytes(result.drive_free_before)}")
        print(f"可清理候选：{format_bytes(result.estimated_reclaimable)}")
        return 0

    return gui_main()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
