import shutil
from pathlib import Path
from uuid import uuid4

from c_drive_cleaner.models import RiskLevel
from c_drive_cleaner.scanner.disk_scanner import DiskScanner


def scratch_dir() -> Path:
    root = Path.cwd() / ".test_work" / uuid4().hex
    root.mkdir(parents=True)
    return root


def test_directory_size_handles_missing_path() -> None:
    root = scratch_dir()
    try:
        size, error = DiskScanner.directory_size(root / "missing")
    finally:
        shutil.rmtree(root, ignore_errors=True)

    assert size == 0
    assert error == "路径不存在"


def test_directory_size_counts_files() -> None:
    root = scratch_dir()
    try:
        (root / "a").write_bytes(b"123")
        nested = root / "nested"
        nested.mkdir()
        (nested / "b").write_bytes(b"4567")

        size, error = DiskScanner.directory_size(root)
    finally:
        shutil.rmtree(root, ignore_errors=True)

    assert size == 7
    assert error is None


def test_rules_include_all_risk_levels(monkeypatch) -> None:
    root = scratch_dir()
    monkeypatch.setenv("LOCALAPPDATA", str(root / "local"))
    monkeypatch.setenv("APPDATA", str(root / "roaming"))
    monkeypatch.setenv("USERPROFILE", str(root / "user"))
    monkeypatch.setenv("PROGRAMDATA", str(root / "programdata"))
    monkeypatch.setenv("SYSTEMDRIVE", "C:")

    try:
        scanner = DiskScanner("C:/")
        items = [scanner._item_from_rule(rule) for rule in __import__(
            "c_drive_cleaner.rules", fromlist=["default_rules", "protected_hints"]
        ).default_rules()]
        protected = [scanner._item_from_rule(rule) for rule in __import__(
            "c_drive_cleaner.rules", fromlist=["default_rules", "protected_hints"]
        ).protected_hints()]
    finally:
        shutil.rmtree(root, ignore_errors=True)

    risks = {item.risk_level for item in [*items, *protected]}
    assert RiskLevel.LOW in risks
    assert RiskLevel.MEDIUM in risks
    assert RiskLevel.HIGH in risks
    assert all(not item.default_selected for item in protected)
