from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class RiskLevel(str, Enum):
    LOW = "低风险"
    MEDIUM = "谨慎清理"
    HIGH = "不建议手动清理"


@dataclass(frozen=True)
class CleanupRule:
    name: str
    path_template: str
    risk_level: RiskLevel
    category: str
    description: str
    default_selected: bool
    requires_admin: bool = False
    deletable: bool = True


@dataclass
class CleanupItem:
    name: str
    path: Path
    size_bytes: int
    risk_level: RiskLevel
    category: str
    description: str
    default_selected: bool
    requires_admin: bool = False
    deletable: bool = True
    error: str | None = None


@dataclass
class LargeFileHint:
    path: Path
    size_bytes: int
    description: str = "大文件提示，仅供人工检查，不会自动删除。"


@dataclass
class ScanResult:
    drive_total: int
    drive_free_before: int
    items: list[CleanupItem] = field(default_factory=list)
    large_files: list[LargeFileHint] = field(default_factory=list)

    @property
    def estimated_reclaimable(self) -> int:
        return sum(
            item.size_bytes
            for item in self.items
            if item.deletable and item.risk_level is not RiskLevel.HIGH
        )


@dataclass
class FailedItem:
    path: Path
    reason: str


@dataclass
class CleanResult:
    freed_bytes: int
    deleted_items: list[CleanupItem]
    failed_items: list[FailedItem]
    drive_free_after: int
