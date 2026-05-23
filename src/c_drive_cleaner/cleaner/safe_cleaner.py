from __future__ import annotations

import shutil
from pathlib import Path

from c_drive_cleaner.models import CleanResult, CleanupItem, FailedItem, RiskLevel
from c_drive_cleaner.utils import drive_stats, safe_resolve


class SafeCleaner:
    def __init__(self, allowed_roots: list[Path]) -> None:
        self.allowed_roots = [safe_resolve(path) for path in allowed_roots]

    @classmethod
    def from_items(cls, items: list[CleanupItem]) -> "SafeCleaner":
        return cls([item.path for item in items if item.deletable and item.risk_level is not RiskLevel.HIGH])

    def clean(self, selected_items: list[CleanupItem], drive_root: Path | str = "C:/") -> CleanResult:
        _total_before, free_before = drive_stats(Path(drive_root))
        deleted: list[CleanupItem] = []
        failed: list[FailedItem] = []

        for item in selected_items:
            if not item.deletable or item.risk_level is RiskLevel.HIGH:
                failed.append(FailedItem(item.path, "该项目不允许由软件删除"))
                continue

            resolved = safe_resolve(item.path)
            if not self.is_allowed(resolved):
                failed.append(FailedItem(item.path, "路径不在内置清理白名单中"))
                continue

            if not resolved.exists():
                deleted.append(item)
                continue

            if self._is_dangerous_root(resolved):
                failed.append(FailedItem(item.path, "拒绝清理系统根目录或用户根目录"))
                continue

            try:
                if resolved.is_file():
                    resolved.unlink()
                else:
                    child_errors = self._clear_directory_contents(resolved)
                    for child_path, reason in child_errors:
                        failed.append(FailedItem(child_path, reason))
                deleted.append(item)
            except OSError as exc:
                failed.append(FailedItem(item.path, str(exc)))

        _total_after, free_after = drive_stats(Path(drive_root))
        return CleanResult(
            freed_bytes=max(0, free_after - free_before),
            deleted_items=deleted,
            failed_items=failed,
            drive_free_after=free_after,
        )

    def is_allowed(self, path: Path) -> bool:
        resolved = safe_resolve(path)
        return any(resolved == root for root in self.allowed_roots)

    @staticmethod
    def _is_dangerous_root(path: Path) -> bool:
        text = str(path).rstrip("\\/").lower()
        dangerous = {
            "c:",
            "c:\\",
            "c:/",
            str(Path.home()).rstrip("\\/").lower(),
            "c:\\windows",
            "c:/windows",
            "c:\\users",
            "c:/users",
        }
        return text in dangerous

    @staticmethod
    def _clear_directory_contents(path: Path) -> list[tuple[Path, str]]:
        errors: list[tuple[Path, str]] = []
        for child in path.iterdir():
            try:
                if child.is_dir() and not child.is_symlink():
                    shutil.rmtree(child)
                else:
                    child.unlink()
            except OSError as exc:
                errors.append((child, str(exc)))
                continue
        return errors
