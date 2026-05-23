# C 盘清理助手

一个保守型 Windows C 盘清理桌面软件。它会先扫描可清理项，按风险分类解释，再由用户勾选确认后清理。

## 直接运行

```powershell
.\dist\CDriveCleaner\CDriveCleaner.exe
```

也可以使用桌面快捷方式 `C盘清理助手.lnk`。

如果还没有打包，也可以运行开发版：

```powershell
set PYTHONPATH=src
python -m c_drive_cleaner
```

未安装 PySide6 时会自动使用内置 `tkinter` 界面。要使用 Qt 界面，再安装依赖：

```powershell
python -m pip install -r requirements.txt
```

命令行验证：

```powershell
set PYTHONPATH=src
python -m c_drive_cleaner --scan-once
```

## 运行测试

```powershell
python -m pytest
```

## 打包

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

打包输出位于 `dist/CDriveCleaner`。把 `CDriveCleaner-portable.zip` 发给别人，解压后双击 `CDriveCleaner.exe` 即可。
