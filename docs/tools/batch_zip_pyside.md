# PySide6 高并发多目录打包 GUI 工具使用指南

这是一个基于 `PySide6` 重新设计并实现的现代暗黑主题 GUI 压缩控制台。它主要解决在 Windows 系统中**多选文件夹**的不便，旨在通过更符合直觉的 **多选文件夹 Dialog**、**鼠标拖拽 (Drag & Drop) 添加** 方式，快速生成并在后台异步调用指定的 Python 3.14t Free-Threaded 极致高并发命令。

---

## 🌟 核心设计特色

1. **不用 tkinter，超现代暗黑界面**：
   - 摆脱传统 `tkinter`/`customtkinter` 风格，使用高品质 `PySide6` 开发。
   - 统一采用经典的 VS Code 暗黑高档护眼主题色系（Charcoal Dark），并对进程输出日志进行多维度的富文本（HTML）高亮显示。
2. **完美支持文件夹多选与拖放**：
   - **多选对话框**：内部重写了 `QFileDialog` 的选择行为。启用非原生对话框并允许 Extended Selection，使用户能够完美地在选择框中**一次性选中多个文件夹**一键添加。
   - **拖放拖拽 (Drag & Drop)**：支持从 Windows 资源管理器直接将多个选中的文件夹拖拽到 GUI 列表，秒级智能添加并去重。
3. **强大的命令行一键构建与预览**：
   - 支持实时配置指定的 Python 解释器（默认定位到 `D:\uv\python\cpython-3.14.0rc3+freethreaded-windows-x86_64-none\python.exe`）。
   - 自动在界面下方的“命令行预览”区域拼接成最完美的 Windows PowerShell 运行命令：
     ```powershell
     & "D:\uv\python\cpython-3.14.0rc3+freethreaded-windows-x86_64-none\python.exe" cli.py "D:\code\zq\chaijie" "D:\code\zq\guanghe-cloud" "D:\code\zq\doubaostream" "D:\code\zq\newrag" -o "D:\code\zq" -t 8
     ```
4. **后台异步进程监控与富文本日志**：
   - 采用多线程 `QThread` 挂载 `subprocess.Popen`。执行打包时，GUI 界面绝不卡死，进程在 Windows 后台保持静默运行（无任何闪烁的黑色 cmd 弹窗）。
   - 解析 CLI 输出，对 `[完成]`、`[失败]`、`[压缩中]` 等标志进行高亮渲染。
   - 提供“强行终止”进程的安全按钮，若发生死锁或想停止，可安全强杀。
5. **无需手动部署依赖（PEP 723 声明）**：
   - 脚本顶部集成符合 PEP 723 规范的脚本元数据：
     ```python
     # /// script
     # requires-python = ">=3.10"
     # dependencies = [
     #     "PySide6",
     # ]
     # ///
     ```
   - 只要系统装有 `uv`，就可以直接通过 `uv run gui_pyside.py` 一键无缝运行，`uv` 会在高速虚拟沙箱内自动按需加载并运行 PySide6，零侵入、极其干净！

---

## 🚀 启动方式

通过 PowerShell 运行以下命令：

```powershell
# 切换至工具包所在目录
cd d:\code\my\batch-zip-tool

# 使用 uv 一键全自动下载依赖并安全启动 GUI
uv run gui_pyside.py
```

---

## 🛠️ 核心源码位置

- **新 GUI 界面**：`@d:\code\my\batch-zip-tool\gui_pyside.py`
- **CLI 命令行后端**：`@d:\code\my\batch-zip-tool\cli.py`
