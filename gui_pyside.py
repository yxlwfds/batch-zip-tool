# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "PySide6",
# ]
# ///

import os
import sys
import subprocess
import shlex
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal, Slot
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QListWidget, QFileDialog,
    QSpinBox, QTextEdit, QGroupBox, QMessageBox, QListView,
    QTreeView, QAbstractItemView, QSplitter
)
from PySide6.QtGui import QIcon, QFont, QColor, QPalette

class ProcessWorker(QThread):
    """异步执行子进程并实时回传日志的 Worker"""
    output_received = Signal(str)
    finished_signal = Signal(int)

    def __init__(self, command, cwd):
        super().__init__()
        self.command = command
        self.cwd = cwd
        self.process = None

    def run(self):
        try:
            # 兼容 Windows 系统的 startupinfo 隐藏控制台黑窗口
            startupinfo = None
            if os.name == 'nt':
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = subprocess.SW_HIDE

            self.process = subprocess.Popen(
                self.command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding='utf-8',
                errors='replace',
                cwd=self.cwd,
                startupinfo=startupinfo,
                shell=True if isinstance(self.command, str) else False
            )

            while True:
                line = self.process.stdout.readline()
                if not line and self.process.poll() is not None:
                    break
                if line:
                    self.output_received.emit(line)

            return_code = self.process.wait()
            self.finished_signal.emit(return_code)
        except Exception as e:
            self.output_received.emit(f"\n[错误] 启动进程失败: {str(e)}\n")
            self.finished_signal.emit(-1)

    def terminate_process(self):
        if self.process:
            try:
                # Windows 下优雅终止
                if os.name == 'nt':
                    subprocess.call(['taskkill', '/F', '/T', '/PID', str(self.process.pid)])
                else:
                    self.process.terminate()
            except Exception as e:
                self.output_received.emit(f"\n[错误] 终止进程失败: {str(e)}\n")


class MultiFolderDialog(QFileDialog):
    """自定义支持多选文件夹的选择框"""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setFileMode(QFileDialog.FileMode.Directory)
        self.setOption(QFileDialog.Option.DontUseNativeDialog, True)
        
        # 寻找 QListView 与 QTreeView 并设置为多选模式
        for view_type in (QListView, QTreeView):
            for view in self.findChildren(view_type):
                view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)


class FolderListWidget(QListWidget):
    """支持拖拽文件/文件夹的列表控件"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                local_path = url.toLocalFile()
                path = Path(local_path)
                if path.exists() and path.is_dir():
                    # 避免重复添加
                    items = [self.item(i).text() for i in range(self.count())]
                    if str(path) not in items:
                        self.addItem(str(path))
            event.acceptProposedAction()
            # 触发父窗口更新命令预览
            parent_win = self.window()
            if hasattr(parent_win, "update_command_preview"):
                parent_win.update_command_preview()
        else:
            super().dropEvent(event)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("适配 Python 3.14t 的高并发多目录压缩 GUI")
        self.resize(1000, 750)
        self.worker = None

        # 主界面排版
        self.init_ui()
        self.update_command_preview()

    def init_ui(self):
        # 调色板：暗黑主题，极其护眼、精美
        palette = QPalette()
        palette.setColor(QPalette.ColorRole.Window, QColor(30, 30, 30))
        palette.setColor(QPalette.ColorRole.WindowText, QColor(220, 220, 220))
        palette.setColor(QPalette.ColorRole.Base, QColor(45, 45, 45))
        palette.setColor(QPalette.ColorRole.AlternateBase, QColor(55, 55, 55))
        palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(255, 255, 220))
        palette.setColor(QPalette.ColorRole.ToolTipText, QColor(220, 220, 220))
        palette.setColor(QPalette.ColorRole.Text, QColor(220, 220, 220))
        palette.setColor(QPalette.ColorRole.Button, QColor(60, 60, 60))
        palette.setColor(QPalette.ColorRole.ButtonText, QColor(240, 240, 240))
        palette.setColor(QPalette.ColorRole.BrightText, Qt.GlobalColor.white)
        palette.setColor(QPalette.ColorRole.Highlight, QColor(0, 122, 204))
        palette.setColor(QPalette.ColorRole.HighlightedText, Qt.GlobalColor.white)
        self.setPalette(palette)

        # 全局样式表
        self.setStyleSheet("""
            QWidget {
                font-family: 'Segoe UI', 'Microsoft YaHei', sans-serif;
                font-size: 13px;
                color: #DCDCDC;
            }
            QGroupBox {
                font-weight: bold;
                border: 1px solid #555555;
                border-radius: 6px;
                margin-top: 12px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }
            QLineEdit, QSpinBox {
                background-color: #2D2D2D;
                border: 1px solid #555555;
                border-radius: 4px;
                padding: 4px;
                color: #DCDCDC;
            }
            QLineEdit:focus, QSpinBox:focus {
                border: 1px solid #007ACC;
            }
            QPushButton {
                background-color: #3C3C3C;
                border: 1px solid #555555;
                border-radius: 4px;
                padding: 5px 12px;
                color: #F0F0F0;
            }
            QPushButton:hover {
                background-color: #4C4C4C;
                border-color: #007ACC;
            }
            QPushButton:pressed {
                background-color: #2D2D2D;
            }
            QPushButton#btn_run {
                background-color: #007ACC;
                font-weight: bold;
                border: none;
            }
            QPushButton#btn_run:hover {
                background-color: #1C97EA;
            }
            QPushButton#btn_run:pressed {
                background-color: #0062A3;
            }
            QPushButton#btn_stop {
                background-color: #C0392B;
                font-weight: bold;
                border: none;
            }
            QPushButton#btn_stop:hover {
                background-color: #E74C3C;
            }
            QPushButton#btn_stop:pressed {
                background-color: #962D22;
            }
            QListWidget {
                background-color: #252526;
                border: 1px solid #454545;
                border-radius: 4px;
            }
            QTextEdit {
                background-color: #1E1E1E;
                border: 1px solid #454545;
                border-radius: 4px;
                font-family: 'Consolas', 'Fira Code', monospace;
                font-size: 12px;
            }
        """)

        # 核心部件布局
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(12)

        # 头部说明
        title_label = QLabel("⚡ 批量多目录并行压缩工具 (3.14t Free-Threaded 极致并行)")
        title_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #56B6C2;")
        main_layout.addWidget(title_label)

        # 1. 环境配置组
        env_group = QGroupBox("1. 环境配置")
        env_layout = QHBoxLayout(env_group)
        env_layout.addWidget(QLabel("Python 解释器:"))
        self.py_path_input = QLineEdit()
        self.py_path_input.setText(r"D:\uv\python\cpython-3.14.0rc3+freethreaded-windows-x86_64-none\python.exe")
        self.py_path_input.textChanged.connect(self.update_command_preview)
        env_layout.addWidget(self.py_path_input)
        
        btn_browse_py = QPushButton("浏览...")
        btn_browse_py.clicked.connect(self.browse_python_exe)
        env_layout.addWidget(btn_browse_py)
        main_layout.addWidget(env_group)

        # 2. 文件夹和参数选择（使用 Splitter 分成左右两边）
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # 2.1 左侧：待压缩文件夹管理
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        folders_group = QGroupBox("2. 待压缩源目录 (支持拖放文件夹/支持多选)")
        folders_layout = QVBoxLayout(folders_group)
        
        self.folder_list = FolderListWidget()
        # 默认加入用户提供的示例文件夹
        default_folders = [
            r"D:\code\zq\chaijie",
            r"D:\code\zq\guanghe-cloud",
            r"D:\code\zq\doubaostream",
            r"D:\code\zq\newrag"
        ]
        for f in default_folders:
            if Path(f).exists():
                self.folder_list.addItem(f)
            else:
                # 即使本地没有这些物理目录，也先列出来作为演示
                self.folder_list.addItem(f)
                
        folders_layout.addWidget(self.folder_list)
        
        btn_layout = QHBoxLayout()
        btn_add_multi = QPushButton("📂 添加文件夹 (多选)")
        btn_add_multi.clicked.connect(self.add_folders_multi)
        btn_layout.addWidget(btn_add_multi)
        
        btn_remove = QPushButton("❌ 移除选中")
        btn_remove.clicked.connect(self.remove_selected_folder)
        btn_layout.addWidget(btn_remove)
        
        btn_clear = QPushButton("🧹 清空列表")
        btn_clear.clicked.connect(self.clear_folders)
        btn_layout.addWidget(btn_clear)
        
        folders_layout.addLayout(btn_layout)
        left_layout.addWidget(folders_group)
        splitter.addWidget(left_widget)

        # 2.2 右侧：输出与线程参数
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        
        param_group = QGroupBox("3. 压缩参数")
        param_layout = QVBoxLayout(param_group)
        
        param_layout.addWidget(QLabel("ZIP 输出保存目录 (-o):"))
        self.output_path_input = QLineEdit()
        self.output_path_input.setText(r"D:\code\zq")
        self.output_path_input.textChanged.connect(self.update_command_preview)
        param_layout.addWidget(self.output_path_input)
        
        btn_browse_out = QPushButton("浏览...")
        btn_browse_out.clicked.connect(self.browse_output_dir)
        param_layout.addWidget(btn_browse_out)
        
        param_layout.addSpacing(15)
        
        thread_layout = QHBoxLayout()
        thread_layout.addWidget(QLabel("并发线程数 (-t):"))
        self.thread_spin = QSpinBox()
        self.thread_spin.setRange(1, 128)
        self.thread_spin.setValue(8)
        self.thread_spin.valueChanged.connect(self.update_command_preview)
        thread_layout.addWidget(self.thread_spin)
        param_layout.addLayout(thread_layout)
        
        param_layout.addStretch()
        right_layout.addWidget(param_group)
        splitter.addWidget(right_widget)
        
        # 设置左右宽度比例
        splitter.setSizes([600, 400])
        main_layout.addWidget(splitter)

        # 3. 命令行预览
        preview_group = QGroupBox("4. 命令行预览")
        preview_layout = QVBoxLayout(preview_group)
        self.cmd_preview = QTextEdit()
        self.cmd_preview.setReadOnly(True)
        self.cmd_preview.setMaximumHeight(70)
        preview_layout.addWidget(self.cmd_preview)
        main_layout.addWidget(preview_group)

        # 4. 执行控制与日志
        log_group = QGroupBox("5. 执行控制与日志")
        log_layout = QVBoxLayout(log_group)
        
        control_btn_layout = QHBoxLayout()
        self.btn_run = QPushButton("⚡ 执行打包")
        self.btn_run.setObjectName("btn_run")
        self.btn_run.clicked.connect(self.start_compression)
        control_btn_layout.addWidget(self.btn_run)
        
        self.btn_stop = QPushButton("🛑 强行终止")
        self.btn_stop.setObjectName("btn_stop")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.stop_compression)
        control_btn_layout.addWidget(self.btn_stop)
        
        log_layout.addLayout(control_btn_layout)
        
        self.log_output = QTextEdit()
        self.log_output.setReadOnly(True)
        log_layout.addWidget(self.log_output)
        
        main_layout.addWidget(log_group)

    def get_cmd_args(self):
        """组装命令行参数"""
        py_path = self.py_path_input.text().strip()
        cli_path = str(Path(__file__).parent / "cli.py")
        
        # 获取所有文件夹
        folders = [self.folder_list.item(i).text().strip() for i in range(self.folder_list.count())]
        output_dir = self.output_path_input.text().strip()
        threads = self.thread_spin.value()
        
        return py_path, cli_path, folders, output_dir, threads

    def update_command_preview(self):
        """实时更新预览框"""
        py_path, cli_path, folders, output_dir, threads = self.get_cmd_args()
        
        if not folders:
            self.cmd_preview.setPlainText("请先在上方添加需要压缩的文件夹。")
            return
            
        cmd_parts = []
        # 构建 Windows PowerShell 友好格式
        cmd_parts.append(f'& "{py_path}"')
        cmd_parts.append(f'"{cli_path}"')
        
        for folder in folders:
            cmd_parts.append(f'"{folder}"')
            
        if output_dir:
            cmd_parts.append(f'-o "{output_dir}"')
            
        cmd_parts.append(f'-t {threads}')
        
        self.cmd_preview.setPlainText(" ".join(cmd_parts))

    @Slot()
    def browse_python_exe(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择 Python 解释器", "C:\\", "Python 解释器 (python.exe);;所有文件 (*)"
        )
        if file_path:
            self.py_path_input.setText(file_path)

    @Slot()
    def browse_output_dir(self):
        dir_path = QFileDialog.getExistingDirectory(self, "选择 ZIP 输出目录", "C:\\")
        if dir_path:
            self.output_path_input.setText(dir_path)

    @Slot()
    def add_folders_multi(self):
        """采用自定义的 MultiFolderDialog 弹出多选文件夹框"""
        dialog = MultiFolderDialog(self, "多选添加待压缩目录")
        if dialog.exec():
            selected_paths = dialog.selectedFiles()
            for p in selected_paths:
                path_obj = Path(p)
                if path_obj.exists() and path_obj.is_dir():
                    # 检查是否重复
                    items = [self.folder_list.item(i).text() for i in range(self.folder_list.count())]
                    if str(path_obj) not in items:
                        self.folder_list.addItem(str(path_obj))
            self.update_command_preview()

    @Slot()
    def remove_selected_folder(self):
        current_row = self.folder_list.currentRow()
        if current_row >= 0:
            self.folder_list.takeItem(current_row)
            self.update_command_preview()
        else:
            QMessageBox.warning(self, "提示", "请先在列表中选中一个要移除的文件夹。")

    @Slot()
    def clear_folders(self):
        self.folder_list.clear()
        self.update_command_preview()

    @Slot()
    def start_compression(self):
        py_path, cli_path, folders, output_dir, threads = self.get_cmd_args()
        
        if not folders:
            QMessageBox.critical(self, "错误", "请先在列表中添加待压缩的文件夹！")
            return
            
        if not py_path or not Path(py_path).exists():
            QMessageBox.warning(self, "警告", "指定的 Python 解释器路径不存在，请检查配置！")
            
        # 组织执行命令
        # 为了保证 Popen 稳定传递含有空格的路径，使用列表传参
        exec_cmd = [py_path, cli_path]
        for f in folders:
            exec_cmd.append(f)
        if output_dir:
            exec_cmd.append("-o")
            exec_cmd.append(output_dir)
        exec_cmd.append("-t")
        exec_cmd.append(str(threads))
        
        # 打印启动日志
        self.log_output.clear()
        self.log_output.append(f"<font color='#56B6C2'><b>🚀 正在启动后台压缩进程...</b></font>")
        self.log_output.append(f"<font color='#7F8C8D'>工作目录: {Path(__file__).parent}</font>")
        self.log_output.append(f"<font color='#7F8C8D'>执行命令: {' '.join(shlex.quote(x) for x in exec_cmd)}</font>")
        self.log_output.append("<font color='#7F8C8D'>----------------------------------------------------------------</font>\n")
        
        self.btn_run.setEnabled(False)
        self.btn_stop.setEnabled(True)
        
        # 异步线程拉起子进程
        self.worker = ProcessWorker(exec_cmd, cwd=str(Path(__file__).parent))
        self.worker.output_received.connect(self.append_log)
        self.worker.finished_signal.connect(self.on_process_finished)
        self.worker.start()

    @Slot(str)
    def append_log(self, text):
        # 对 cli.py 返回的各种控制台色彩/标签做轻度 HTML 高亮，使 GUI 日志精致美妙
        text_html = text.strip()
        if not text_html:
            return
            
        # 移除可能存在的 ANSI 颜色控制字符以避免乱码
        ansi_escapes = [
            "\033[1m", "\033[22m", "\033[31m", "\033[32m", "\033[33m", "\033[34m", 
            "\033[35m", "\033[36m", "\033[37m", "\033[39m", "\033[0m"
        ]
        for escape in ansi_escapes:
            text_html = text_html.replace(escape, "")
            
        # 日志高亮处理
        if "√" in text_html or "成功" in text_html:
            self.log_output.append(f"<font color='#98C379'>{text_html}</font>")
        elif "×" in text_html or "错误" in text_html or "失败" in text_html:
            self.log_output.append(f"<font color='#E06C75'><b>{text_html}</b></font>")
        elif "!!" in text_html or "警告" in text_html or "排除目录" in text_html:
            self.log_output.append(f"<font color='#D19A66'>{text_html}</font>")
        elif "压缩中" in text_html or "正在准备" in text_html:
            self.log_output.append(f"<font color='#61AFEF'>{text_html}</font>")
        elif text_html.startswith("===") or text_html.startswith("---"):
            self.log_output.append(f"<font color='#56B6C2'>{text_html}</font>")
        else:
            self.log_output.append(text_html)

    @Slot(int)
    def on_process_finished(self, return_code):
        self.btn_run.setEnabled(True)
        self.btn_stop.setEnabled(False)
        if return_code == 0:
            self.log_output.append(f"\n<font color='#98C379'><b>🎉 任务已全部完成！(退出代码: {return_code})</b></font>")
        else:
            self.log_output.append(f"\n<font color='#E06C75'><b>❌ 后台任务中断或发生错误！(退出代码: {return_code})</b></font>")

    @Slot()
    def stop_compression(self):
        if self.worker and self.worker.isRunning():
            reply = QMessageBox.question(
                self, "终止进程", "确定要强行终止当前的压缩任务吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.worker.terminate_process()
                self.log_output.append(f"\n<font color='#E06C75'><b>🛑 用户强行终止了任务！</b></font>")


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
