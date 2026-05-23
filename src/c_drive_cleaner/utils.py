from __future__ import annotations

import os
from pathlib import Path


def format_bytes(size: int) -> str:
    value = float(max(size, 0))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.2f} {unit}"
        value /= 1024
    return f"{value:.2f} TB"


def drive_stats(root: Path = Path("C:/")) -> tuple[int, int]:
    usage = os.statvfs(root) if hasattr(os, "statvfs") else None
    if usage is not None:
        total = usage.f_frsize * usage.f_blocks
        free = usage.f_frsize * usage.f_bavail
        return total, free

    import shutil

    total, _used, free = shutil.disk_usage(root)
    return total, free


def safe_resolve(path: Path) -> Path:
    return path.expanduser().resolve(strict=False)
