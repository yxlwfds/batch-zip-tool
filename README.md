# 📁 Windows 智能打包压缩工具 (Single-Package & Multi-Threaded Batch)

> **💡 迁移与环境修复说明**：
> 本工具已成功从 `MiniCPM-Desk-Pet-main/tools/batch-zip-tool` 迁移到独立目录 `d:\code\my\batch-zip-tool` 下。
> 已经完美修复并配置了 `uv` 虚拟环境，在项目根目录下通过 `.python-version` 锁定了 **Python 3.14t (Free-Threaded 自由线程版)**。
> 现在你无需任何繁琐配置，直接在当前目录下运行 `uv sync` 或 `uv run gui.py`，即可一键享受 GIL-free 的极致多核压缩体验！

这是一个精美、高效且专为 **Python 自由线程 (Free-Threaded)** 进行多核优化的智能打包压缩工具。它支持将整个源文件夹**合并压缩为单一的完整 `.zip` 压缩包**（默认），也支持将各个一阶子目录**批量压缩为独立的多个 `.zip` 包**。在压缩过程中，它会自动过滤排除 `.venv`、`node_modules`、`dist` 等无用开发目录，大幅压缩包体积。

## 🌟 核心特性

1. **双模智能打包**：
   - **合并打包 (默认/推荐)**：将整个源目录完整、全量打包压缩为一个以源目录命名的 `.zip` 文件。自动支持高速内存预扫描，提供**逐文件级、极其平滑的高精度进度反馈**（如 `531 / 2500` 文件），并具备 `1%` 变动率平滑日志控制，防止过多的日志刷新卡死 GUI。
   - **分目录独立打包**：保留之前的多包批量模式，将各一阶子目录分别压缩为对应的独立 `.zip`。
2. **Python 3.14t 自由线程 (GIL-free) 多核压缩优化**：
   - 传统的 Python 在多线程下受限于 **GIL (全局解释器锁)**，在进行 zlib 压缩等 CPU 密集计算时依然是单核串行。
   - 在 **Python 3.14t / 3.13t (Free-Threaded)** 模式下，当使用“分目录打包”时，本工具通过 `ThreadPoolExecutor` 分发的多个压缩线程能**真正并行跑在多个 CPU 核心上**，实现硬件级的并发压缩，提速高达数倍！
3. **现代美观的 GUI 界面与零依赖退避**：
   - 优先加载基于 `customtkinter` 的现代暗黑/亮色主题界面，具有丝滑的圆角与模式响应。
   - 具备**零依赖优雅回退**：若未安装 `customtkinter`（例如无网环境或新解释器中），会自动无缝切换至高兼容性的精美原生 `tkinter.ttk` 界面，保证 100% 可用性。
4. **彻底防卡死架构**：
   - 界面主线程与核心压缩线程完全解耦。
   - 采用安全的 `Threading + Queue + tkinter.after` 定时轮询机制，即使压缩 10GB 以上的文件，GUI 窗口依然顺畅拖动、刷新，不卡死。
5. **包管理生态化 (UV 管理)**：
   - 配置了 `pyproject.toml`，由现代超快 Python 包管理器 `uv` 进行依赖和虚拟环境的统一管理。

---

## 🚀 运行与使用

你可以直接在该目录下使用 `uv` 来运行程序，无需手动激活虚拟环境：

### 1. 启动 GUI 界面 (推荐)

使用 `uv run` 启动（如果本地安装了 `customtkinter`，它将自动进入现代 GUI 模式）：

```powershell
uv run gui.py
```

### 2. 在 Python 3.14t (自由线程模式) 下启动

如果你本地安装了支持自由线程的 `python3.14t` 或 `python3.13t`，你可以使用它来获得多核并行的压缩快感：

```powershell
# 使用指定的自由线程 Python 运行
uv run --python python@3.14t gui.py

# 或者直接用系统中的自由线程解释器
python3.14t gui.py
```

> **提示**：GUI 界面顶部右侧会自动检测并显示 `⚡ Python 3.14t 自由线程模式：已启用`，此时你可以将“最大线程数”滑块调高（例如调到你 CPU 逻辑核心数），你将体验到真正的多核并行打包。

### 3. 全新彩色命令行界面 (CLI 模式)

本工具全新提供了一个功能强大、高颜值、且支持交互式引导的命令行工具 `cli.py`：

#### A. 交互式向导模式（直接运行）
如果您不想记复杂的参数，直接运行 `cli.py` 即可进入精心设计的向导模式。根据中文提示逐步回车配置，即可完成打包！
```powershell
uv run cli.py
```

#### B. 快捷参数模式
如果您想在终端/自动化脚本中快速打包，也可以传入对应的命令行参数：
```powershell
# 1. 批量将子目录打包到 D:\backups 目录下
uv run cli.py "C:\projects" -m batch -o "D:\backups" -t 8

# 2. 将整个目录全量打包成一个压缩包 (使用 Python 3.14t)
uv run --python python@3.14t cli.py "C:\projects\my_app" -m single -o "D:\output\my_app.zip"

# 3. 指定排除特定的开发子目录
uv run cli.py "C:\projects" -e ".git,node_modules,temp"
```

可以使用 `uv run cli.py --help` 随时查看全部支持的参数选项。

---

## 🛠️ 排除过滤列表

在递归扫描子目录文件时，程序默认屏蔽并跳过以下目录：
*   `.venv` (Python 虚拟环境)
*   `node_modules` (Node 依赖)
*   `dist` (构建打包输出)
*   `__pycache__` (Python 缓存)
*   `.idea` / `.vscode` (IDE 配置文件)

你可以直接在 GUI 界面文本框内通过英文逗号 `,` 添加或删除需要屏蔽的文件夹名称。
