from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from c_drive_cleaner.cleaner import SafeCleaner
from c_drive_cleaner.models import CleanupItem, RiskLevel, ScanResult
from c_drive_cleaner.scanner import DiskScanner
from c_drive_cleaner.utils import format_bytes


class TkCleanerApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("C盘清理助手")
        self.geometry("1120x720")
        self.scan_result: ScanResult | None = None
        self.selected: set[int] = set()
        self.item_by_row: dict[str, int] = {}

        self.summary = tk.StringVar(value="点击“开始扫描”检查 C 盘可清理内容。")
        ttk.Label(self, textvariable=self.summary, wraplength=1040).pack(fill="x", padx=12, pady=10)

        self.progress = ttk.Progressbar(self, mode="determinate")
        self.progress.pack(fill="x", padx=12)

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=12, pady=10)

        self.trees: dict[RiskLevel, ttk.Treeview] = {}
        for risk in (RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.HIGH):
            tree = self._make_tree()
            self.trees[risk] = tree
            self.notebook.add(tree, text=risk.value)

        self.large_tree = ttk.Treeview(self.notebook, columns=("size", "path", "description"), show="headings")
        for col, text, width in (("size", "大小", 110), ("path", "路径", 620), ("description", "说明", 330)):
            self.large_tree.heading(col, text=text)
            self.large_tree.column(col, width=width, anchor="w")
        self.notebook.add(self.large_tree, text="大文件提示")

        button_bar = ttk.Frame(self)
        button_bar.pack(fill="x", padx=12, pady=(0, 12))
        self.scan_button = ttk.Button(button_bar, text="开始扫描", command=self.start_scan)
        self.scan_button.pack(side="left")
        self.clean_button = ttk.Button(button_bar, text="清理已勾选项目", command=self.clean_selected, state="disabled")
        self.clean_button.pack(side="left", padx=8)
        ttk.Label(button_bar, text="提示：双击条目可切换勾选；高风险项不能勾选。").pack(side="left", padx=12)

    def _make_tree(self) -> ttk.Treeview:
        columns = ("selected", "name", "size", "path", "description", "permission", "status")
        tree = ttk.Treeview(self.notebook, columns=columns, show="headings")
        config = [
            ("selected", "选择", 60),
            ("name", "名称", 150),
            ("size", "大小", 100),
            ("path", "路径", 360),
            ("description", "说明", 320),
            ("permission", "权限", 90),
            ("status", "状态", 120),
        ]
        for col, text, width in config:
            tree.heading(col, text=text)
            tree.column(col, width=width, anchor="w")
        tree.bind("<Double-1>", self.toggle_current_item)
        return tree

    def start_scan(self) -> None:
        self.scan_button.config(state="disabled")
        self.clean_button.config(state="disabled")
        self.summary.set("正在扫描，请稍等...")
        self.progress.config(mode="indeterminate")
        self.progress.start(10)
        threading.Thread(target=self._scan_in_background, daemon=True).start()

    def _scan_in_background(self) -> None:
        result = DiskScanner("C:/").scan()
        self.after(0, lambda: self.show_scan_result(result))

    def show_scan_result(self, result: ScanResult) -> None:
        self.scan_result = result
        self.selected.clear()
        self.item_by_row.clear()
        for tree in self.trees.values():
            for row in tree.get_children():
                tree.delete(row)
        for row in self.large_tree.get_children():
            self.large_tree.delete(row)

        used = result.drive_total - result.drive_free_before
        self.summary.set(
            f"C盘总容量：{format_bytes(result.drive_total)}    "
            f"已用：{format_bytes(used)}    "
            f"剩余：{format_bytes(result.drive_free_before)}    "
            f"可清理候选：{format_bytes(result.estimated_reclaimable)}"
        )

        for index, item in enumerate(result.items):
            if item.default_selected:
                self.selected.add(index)
            self._append_item(index, item)
        for hint in result.large_files:
            self.large_tree.insert("", "end", values=(format_bytes(hint.size_bytes), str(hint.path), hint.description))

        self.progress.stop()
        self.progress.config(mode="determinate", value=100)
        self.scan_button.config(state="normal")
        self.clean_button.config(state="normal")

    def _append_item(self, index: int, item: CleanupItem) -> None:
        tree = self.trees[item.risk_level]
        mark = "☑" if index in self.selected else "☐"
        if not item.deletable or item.risk_level is RiskLevel.HIGH or item.size_bytes == 0:
            mark = "—"
        row_id = tree.insert(
            "",
            "end",
            values=(
                mark,
                item.name,
                format_bytes(item.size_bytes),
                str(item.path),
                item.description,
                "需要管理员" if item.requires_admin else "普通权限",
                item.error or ("可清理" if item.deletable else "仅提示"),
            ),
        )
        self.item_by_row[row_id] = index

    def toggle_current_item(self, event: object) -> None:
        tree = event.widget  # type: ignore[attr-defined]
        row_id = tree.focus()
        if not row_id or row_id not in self.item_by_row or not self.scan_result:
            return
        index = self.item_by_row[row_id]
        item = self.scan_result.items[index]
        if not item.deletable or item.risk_level is RiskLevel.HIGH or item.size_bytes == 0:
            return
        if index in self.selected:
            self.selected.remove(index)
        else:
            self.selected.add(index)
        values = list(tree.item(row_id, "values"))
        values[0] = "☑" if index in self.selected else "☐"
        tree.item(row_id, values=values)

    def clean_selected(self) -> None:
        if not self.scan_result:
            return
        selected_items = [self.scan_result.items[index] for index in sorted(self.selected)]
        if not selected_items:
            messagebox.showinfo("没有选择", "请先勾选要清理的项目。")
            return

        size = sum(item.size_bytes for item in selected_items)
        if not messagebox.askyesno(
            "确认清理",
            f"准备清理 {len(selected_items)} 项，预计释放 {format_bytes(size)}。\n\n"
            "软件只会清空白名单缓存目录内容，是否继续？",
        ):
            return

        cleaner = SafeCleaner.from_items(self.scan_result.items)
        result = cleaner.clean(selected_items, Path("C:/"))
        failed = "\n".join(f"{item.path}: {item.reason}" for item in result.failed_items[:5])
        text = f"清理完成，实际释放 {format_bytes(result.freed_bytes)}。"
        if result.failed_items:
            text += f"\n\n有 {len(result.failed_items)} 项未能完全清理：\n{failed}"
        messagebox.showinfo("清理结果", text)
        self.start_scan()


def main() -> int:
    app = TkCleanerApp()
    app.mainloop()
    return 0
