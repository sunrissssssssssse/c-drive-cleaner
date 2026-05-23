from __future__ import annotations

import sys
from pathlib import Path

try:
    from PySide6.QtCore import Qt, QThread, Signal
    from PySide6.QtWidgets import (
        QApplication,
        QCheckBox,
        QHeaderView,
        QLabel,
        QMainWindow,
        QMessageBox,
        QPushButton,
        QProgressBar,
        QTableWidget,
        QTableWidgetItem,
        QTabWidget,
        QVBoxLayout,
        QWidget,
    )
except ImportError as exc:  # pragma: no cover
    raise SystemExit("缺少 PySide6。请先运行：python -m pip install -r requirements.txt") from exc

from c_drive_cleaner.cleaner import SafeCleaner
from c_drive_cleaner.models import CleanupItem, RiskLevel, ScanResult
from c_drive_cleaner.scanner import DiskScanner
from c_drive_cleaner.utils import format_bytes


class ScanWorker(QThread):
    finished_scan = Signal(object)

    def run(self) -> None:
        result = DiskScanner("C:/").scan()
        self.finished_scan.emit(result)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("C盘清理助手")
        self.resize(1040, 720)
        self.scan_result: ScanResult | None = None
        self.checkboxes: dict[int, QCheckBox] = {}

        root = QWidget()
        layout = QVBoxLayout(root)

        self.summary = QLabel("点击“开始扫描”检查 C 盘可清理内容。")
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)

        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        self.tabs = QTabWidget()
        self.tables: dict[RiskLevel, QTableWidget] = {}
        for risk in (RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.HIGH):
            table = QTableWidget(0, 7)
            table.setHorizontalHeaderLabels(["选择", "名称", "大小", "路径", "说明", "权限", "状态"])
            table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
            table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
            table.setAlternatingRowColors(True)
            self.tables[risk] = table
            self.tabs.addTab(table, risk.value)
        layout.addWidget(self.tabs)

        self.large_files = QTableWidget(0, 3)
        self.large_files.setHorizontalHeaderLabels(["大小", "路径", "说明"])
        self.large_files.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tabs.addTab(self.large_files, "大文件提示")

        self.scan_button = QPushButton("开始扫描")
        self.scan_button.clicked.connect(self.start_scan)
        layout.addWidget(self.scan_button)

        self.clean_button = QPushButton("清理已勾选项目")
        self.clean_button.setEnabled(False)
        self.clean_button.clicked.connect(self.clean_selected)
        layout.addWidget(self.clean_button)

        self.setCentralWidget(root)

    def start_scan(self) -> None:
        self.scan_button.setEnabled(False)
        self.clean_button.setEnabled(False)
        self.summary.setText("正在扫描，请稍等...")
        self.progress.setRange(0, 0)
        self.worker = ScanWorker()
        self.worker.finished_scan.connect(self.show_scan_result)
        self.worker.start()

    def show_scan_result(self, result: ScanResult) -> None:
        self.scan_result = result
        self.checkboxes.clear()
        for table in self.tables.values():
            table.setRowCount(0)
        self.large_files.setRowCount(0)

        used = result.drive_total - result.drive_free_before
        self.summary.setText(
            "C盘总容量：{total}    已用：{used}    剩余：{free}    可清理候选：{reclaim}".format(
                total=format_bytes(result.drive_total),
                used=format_bytes(used),
                free=format_bytes(result.drive_free_before),
                reclaim=format_bytes(result.estimated_reclaimable),
            )
        )

        for index, item in enumerate(result.items):
            self._append_cleanup_item(index, item)
        for hint in result.large_files:
            row = self.large_files.rowCount()
            self.large_files.insertRow(row)
            self.large_files.setItem(row, 0, QTableWidgetItem(format_bytes(hint.size_bytes)))
            self.large_files.setItem(row, 1, QTableWidgetItem(str(hint.path)))
            self.large_files.setItem(row, 2, QTableWidgetItem(hint.description))

        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        self.scan_button.setEnabled(True)
        self.clean_button.setEnabled(True)

    def _append_cleanup_item(self, index: int, item: CleanupItem) -> None:
        table = self.tables[item.risk_level]
        row = table.rowCount()
        table.insertRow(row)

        checkbox = QCheckBox()
        checkbox.setChecked(item.default_selected)
        checkbox.setEnabled(item.deletable and item.risk_level is not RiskLevel.HIGH and item.size_bytes > 0)
        self.checkboxes[index] = checkbox
        table.setCellWidget(row, 0, checkbox)

        table.setItem(row, 1, QTableWidgetItem(item.name))
        table.setItem(row, 2, QTableWidgetItem(format_bytes(item.size_bytes)))
        table.setItem(row, 3, QTableWidgetItem(str(item.path)))
        table.setItem(row, 4, QTableWidgetItem(item.description))
        table.setItem(row, 5, QTableWidgetItem("需要管理员" if item.requires_admin else "普通权限"))
        table.setItem(row, 6, QTableWidgetItem(item.error or ("可清理" if item.deletable else "仅提示")))

    def clean_selected(self) -> None:
        if not self.scan_result:
            return
        selected = [
            self.scan_result.items[index]
            for index, checkbox in self.checkboxes.items()
            if checkbox.isChecked()
        ]
        if not selected:
            QMessageBox.information(self, "没有选择", "请先勾选要清理的项目。")
            return
        size = sum(item.size_bytes for item in selected)
        answer = QMessageBox.question(
            self,
            "确认清理",
            f"准备清理 {len(selected)} 项，预计释放 {format_bytes(size)}。\n\n软件只会清空白名单缓存目录内容，是否继续？",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        cleaner = SafeCleaner.from_items(self.scan_result.items)
        result = cleaner.clean(selected, Path("C:/"))
        failed_text = "\n".join(f"{item.path}: {item.reason}" for item in result.failed_items[:5])
        message = f"清理完成，实际释放 {format_bytes(result.freed_bytes)}。"
        if result.failed_items:
            message += f"\n\n有 {len(result.failed_items)} 项未能完全清理：\n{failed_text}"
        QMessageBox.information(self, "清理结果", message)
        self.start_scan()


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()
