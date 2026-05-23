from __future__ import annotations

import os
from pathlib import Path

from c_drive_cleaner.models import CleanupItem, CleanupRule, LargeFileHint, ScanResult
from c_drive_cleaner.rules import default_rules, protected_hints
from c_drive_cleaner.utils import drive_stats, safe_resolve


class DiskScanner:
    def __init__(self, drive_root: Path | str = "C:/") -> None:
        self.drive_root = Path(drive_root)

    def scan(self, include_large_files: bool = True) -> ScanResult:
        total, free = drive_stats(self.drive_root)
        items = [self._item_from_rule(rule) for rule in [*default_rules(), *protected_hints()]]
        large_files = self._large_file_hints() if include_large_files else []
        return ScanResult(
            drive_total=total,
            drive_free_before=free,
            items=items,
            large_files=large_files,
        )

    def _item_from_rule(self, rule: CleanupRule) -> CleanupItem:
        path = safe_resolve(Path(self._expand(rule.path_template)))
        size, error = self.directory_size(path)
        return CleanupItem(
            name=rule.name,
            path=path,
            size_bytes=size,
            risk_level=rule.risk_level,
            category=rule.category,
            description=rule.description,
            default_selected=rule.default_selected and rule.deletable and size > 0,
            requires_admin=rule.requires_admin,
            deletable=rule.deletable,
            error=error,
        )

    @staticmethod
    def directory_size(path: Path) -> tuple[int, str | None]:
        if not path.exists():
            return 0, "路径不存在"
        if path.is_file():
            try:
                return path.stat().st_size, None
            except OSError as exc:
                return 0, str(exc)

        total = 0
        errors: list[str] = []
        for root, _dirs, files in os.walk(path, topdown=True, onerror=lambda exc: errors.append(str(exc))):
            for filename in files:
                file_path = Path(root) / filename
                try:
                    total += file_path.stat().st_size
                except OSError as exc:
                    if len(errors) < 3:
                        errors.append(str(exc))
        return total, "; ".join(errors) if errors else None

    def _large_file_hints(self, threshold: int = 500 * 1024 * 1024, limit: int = 30) -> list[LargeFileHint]:
        search_roots = [Path(os.environ.get("USERPROFILE", "")), Path(os.environ.get("PROGRAMDATA", ""))]
        hints: list[LargeFileHint] = []
        for root in search_roots:
            if not root.exists():
                continue
            for dirpath, dirnames, filenames in os.walk(root, topdown=True):
                dirnames[:] = [d for d in dirnames if d not in {"Windows", "System Volume Information"}]
                for filename in filenames:
                    path = Path(dirpath) / filename
                    try:
                        size = path.stat().st_size
                    except OSError:
                        continue
                    if size >= threshold:
                        hints.append(LargeFileHint(path=path, size_bytes=size))
                        hints.sort(key=lambda item: item.size_bytes, reverse=True)
                        del hints[limit:]
        return hints

    def _expand(self, template: str) -> str:
        values = {
            "SYSTEMDRIVE": os.environ.get("SYSTEMDRIVE", "C:"),
            "LOCALAPPDATA": os.environ.get("LOCALAPPDATA", ""),
            "APPDATA": os.environ.get("APPDATA", ""),
            "USERPROFILE": os.environ.get("USERPROFILE", ""),
            "PROGRAMDATA": os.environ.get("PROGRAMDATA", r"C:\ProgramData"),
        }
        return template.format(**values)
