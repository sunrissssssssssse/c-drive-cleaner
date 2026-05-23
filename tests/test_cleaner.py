import shutil
from pathlib import Path
from uuid import uuid4

from c_drive_cleaner.cleaner.safe_cleaner import SafeCleaner
from c_drive_cleaner.models import CleanupItem, RiskLevel


def scratch_dir() -> Path:
    root = Path.cwd() / ".test_work" / uuid4().hex
    root.mkdir(parents=True)
    return root


def make_item(path: Path, risk: RiskLevel = RiskLevel.LOW, deletable: bool = True) -> CleanupItem:
    return CleanupItem(
        name="test",
        path=path,
        size_bytes=1,
        risk_level=risk,
        category="推荐清理",
        description="test",
        default_selected=True,
        deletable=deletable,
    )


def test_cleaner_rejects_non_whitelisted_path() -> None:
    root = scratch_dir()
    try:
        allowed = root / "allowed"
        blocked = root / "blocked"
        allowed.mkdir()
        blocked.mkdir()

        cleaner = SafeCleaner([allowed])

        assert not cleaner.is_allowed(blocked)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_cleaner_rejects_high_risk_item() -> None:
    root = scratch_dir()
    try:
        item = make_item(root / "pagefile.sys", RiskLevel.HIGH, deletable=False)
        cleaner = SafeCleaner.from_items([item])

        result = cleaner.clean([item], root)

        assert result.failed_items
        assert result.deleted_items == []
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_cleaner_clears_directory_contents() -> None:
    root = scratch_dir()
    try:
        cache = root / "cache"
        cache.mkdir()
        (cache / "a.txt").write_text("hello", encoding="utf-8")
        nested = cache / "nested"
        nested.mkdir()
        (nested / "b.txt").write_text("world", encoding="utf-8")

        item = make_item(cache)
        cleaner = SafeCleaner.from_items([item])
        result = cleaner.clean([item], root)

        assert not any(cache.iterdir())
        assert result.failed_items == []
        assert result.deleted_items == [item]
    finally:
        shutil.rmtree(root, ignore_errors=True)
