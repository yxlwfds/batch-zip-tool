import os
import sys
import argparse
from pathlib import Path
from core import batch_zip_directories, zip_single_full_package, DEFAULT_EXCLUDE_DIRS

# 确保在 Windows 环境下，由于终端编码问题打印 emoji 等 Unicode 字符时不会崩溃
if sys.platform == 'win32':
    try:
        getattr(sys.stdout, 'reconfigure')(encoding='utf-8', errors='replace')
        getattr(sys.stderr, 'reconfigure')(encoding='utf-8', errors='replace')
    except Exception:
        pass

# 覆盖 print 函数以提供最强鲁棒性，防止重定向或特殊终端下产生 UnicodeEncodeError
_original_print = print
def print(*args, **kwargs):
    try:
        _original_print(*args, **kwargs)
    except UnicodeEncodeError:
        encoding = (sys.stdout.encoding if sys.stdout else None) or 'utf-8'
        safe_args = []
        for arg in args:
            if isinstance(arg, str):
                safe_args.append(arg.encode(encoding, errors='replace').decode(encoding))
            else:
                safe_args.append(arg)
        try:
            _original_print(*safe_args, **kwargs)
        except Exception:
            # 极限退路：完全忽略无法打印的字符并以 ascii 输出
            try:
                clean_args = [str(arg).encode('ascii', errors='ignore').decode('ascii') for arg in args]
                _original_print(*clean_args, **kwargs)
            except Exception:
                pass

def is_free_threaded() -> bool:
    """检测是否运行在 Python 3.13t/3.14t 自由线程 (GIL-free) 模式下"""
    try:
        return not sys._is_gil_enabled()
    except AttributeError:
        return False

# 尝试导入 colorama 或定义 Fallback 样式，以便在 Windows 下输出彩色字符
try:
    from colorama import init, Fore, Style
    init(autoreset=True)
    GREEN = Fore.GREEN
    YELLOW = Fore.YELLOW
    RED = Fore.RED
    BLUE = Fore.BLUE
    CYAN = Fore.CYAN
    RESET = Style.RESET_ALL
    BOLD = Style.BRIGHT
except ImportError:
    # 终端若无 colorama 则使用 Fallback 空字符串样式
    GREEN = YELLOW = RED = BLUE = CYAN = RESET = BOLD = ""

BANNER = rf"""
{CYAN}{BOLD}============================================================
      📁 Windows 批量/全量高并发压缩控制台 (CLI)
      优化适配：Python 3.14t Free-Threaded 自由线程模式
============================================================{RESET}
"""

def print_banner():
    print(BANNER)
    free_threaded = is_free_threaded()
    status_color = GREEN if free_threaded else YELLOW
    status_text = "⚡ Python 3.14t 自由线程模式：已启用 (多核无 GIL 极致并行)" if free_threaded else "ℹ️ 标准 Python 模式 (多线程协作)"
    print(f"环境状态: {status_color}{BOLD}{status_text}{RESET}\n")

def terminal_log(msg: str):
    """供 core 引擎回调的精美命令行日志打印"""
    msg_stripped = msg.strip()
    if msg_stripped.startswith("[完成]"):
        print(f"{GREEN}{BOLD}√ {msg_stripped[4:].strip()}{RESET}")
    elif msg_stripped.startswith("[失败]"):
        print(f"{RED}{BOLD}× {msg_stripped[4:].strip()}{RESET}")
    elif msg_stripped.startswith("[异常]"):
        print(f"{RED}{BOLD}!! {msg_stripped[4:].strip()}{RESET}")
    elif msg_stripped.startswith("  [压缩中]") or msg_stripped.startswith("  [提交任务]"):
        print(f"  {BLUE}{msg_stripped}{RESET}")
    elif "排除目录:" in msg_stripped:
        print(f"  {YELLOW}• {msg_stripped}{RESET}")
    elif msg_stripped.startswith("===") or msg_stripped.startswith("---"):
        print(f"{CYAN}{msg_stripped}{RESET}")
    else:
        print(f"ℹ️ {msg_stripped}")

def interactive_mode():
    """交互式引导模式（当用户直接无参数启动时）"""
    print_banner()
    print(f"{BOLD}💡 提示: 您当前正处于交互式引导模式，也可以使用命令行参数快速执行（执行 python cli.py -h 了解详情）。{RESET}\n")
    
    # 1. 选择压缩模式
    print(f"{BOLD}请选择压缩模式:{RESET}")
    print(f"  {CYAN}A{RESET}. 【批量压缩一阶子目录】 (将源目录下每个子目录分别压缩成独立的 .zip 文件)")
    print(f"  {CYAN}B{RESET}. 【打包单一完整压缩包】 (将整个源目录打包压缩成一个单独的 .zip 文件)")
    
    while True:
        choice = input(f"请输入选择 ({CYAN}A{RESET}/{CYAN}B{RESET}) [默认: A]: ").strip().upper()
        if not choice:
            choice = "A"
        if choice in ["A", "B"]:
            break
        print(f"{RED}输入无效，请重新输入 A 或 B。{RESET}")
    
    print("-" * 50)
    
    # 2. 获取源目录
    while True:
        src_input = input("请输入源目录绝对路径: ").strip()
        if not src_input:
            print(f"{RED}源目录不能为空。{RESET}")
            continue
        src_path = Path(src_input).resolve()
        if not src_path.exists():
            print(f"{RED}路径不存在，请重新输入一个有效的目录路径。{RESET}")
            continue
        if not src_path.is_dir():
            print(f"{RED}输入的路径不是一个目录。{RESET}")
            continue
        break
        
    print("-" * 50)
    
    # 3. 参数配置
    if choice == "A":
        # 批量子目录模式参数
        out_input = input("请输入 ZIP 输出目录 [默认: 与源目录一致]: ").strip()
        output_dir = out_input if out_input else None
        
        exclude_input = input(f"请输入需排除的子目录（用逗号分隔） [默认: {','.join(DEFAULT_EXCLUDE_DIRS)}]: ").strip()
        if exclude_input:
            exclude_dirs = {d.strip() for d in exclude_input.split(",") if d.strip()}
        else:
            exclude_dirs = DEFAULT_EXCLUDE_DIRS
            
        default_workers = os.cpu_count() or 4
        workers_input = input(f"最高并发压缩线程数 [1-{default_workers*4}] [默认: {default_workers}]: ").strip()
        try:
            max_workers = int(workers_input) if workers_input else default_workers
        except ValueError:
            max_workers = default_workers
            
        print(f"\n{GREEN}{BOLD}>>> 正在准备批量子目录并行压缩任务...{RESET}\n")
        res = batch_zip_directories(
            parent_dir=str(src_path),
            output_dir=output_dir,
            exclude_dirs=exclude_dirs,
            max_workers=max_workers,
            log_callback=terminal_log
        )
    else:
        # 单个合并打包模式参数
        default_out = src_path.parent / f"{src_path.name}.zip"
        out_input = input(f"请输入输出 ZIP 文件绝对路径 [默认: {default_out}]: ").strip()
        zip_filepath = out_input if out_input else str(default_out)
        
        exclude_input = input(f"请输入需排除的子目录（用逗号分隔） [默认: {','.join(DEFAULT_EXCLUDE_DIRS)}]: ").strip()
        if exclude_input:
            exclude_dirs = {d.strip() for d in exclude_input.split(",") if d.strip()}
        else:
            exclude_dirs = DEFAULT_EXCLUDE_DIRS
            
        print(f"\n{GREEN}{BOLD}>>> 正在准备打包全量单压缩包任务...{RESET}\n")
        res = zip_single_full_package(
            src_dir=str(src_path),
            zip_filepath=zip_filepath,
            exclude_dirs=exclude_dirs,
            log_callback=terminal_log
        )
        
    print("\n" + "=" * 50)
    if res["success"]:
        print(f"{GREEN}{BOLD}🎉 任务成功完成: {res['message']}{RESET}")
    else:
        print(f"{RED}{BOLD}❌ 任务失败: {res['message']} | 原因: {res['error']}{RESET}")
    print("=" * 50)

def main():
    # 检测是否提供了任何参数。如果没有提供，自动回退到交互式向导模式！
    if len(sys.argv) == 1:
        interactive_mode()
        return

    parser = argparse.ArgumentParser(
        description="Windows 批量子目录并行压缩工具 CLI 控制台 (适配 Python 3.14t Free-Threaded)"
    )
    parser.add_argument("src_dirs", nargs="+", help="源目录路径（可传入一个或多个具体的文件夹目录）")
    parser.add_argument("-m", "--mode", choices=["batch", "single"], default="batch",
                        help="压缩模式：batch = 分别打包其子目录（默认）；single = 将整个目录合并打包成一个 ZIP（仅在传入单个目录时生效）")
    parser.add_argument("-o", "--output", help="输出路径。对于 batch 模式/多路径模式：是输出文件夹；对于 single 模式：是生成的 .zip 文件路径")
    parser.add_argument("-t", "--threads", type=int, default=os.cpu_count() or 4,
                        help="并发工作的线程数 (仅对并行压缩生效，默认值为 CPU 核心数)")
    parser.add_argument("-e", "--exclude", help="需要排除的文件夹名称，使用逗号分隔 (例如: .git,node_modules)")
    
    args = parser.parse_args()
    
    print_banner()
    
    # 解析排除目录
    if args.exclude:
        exclude_dirs = {d.strip() for d in args.exclude.split(",") if d.strip()}
    else:
        exclude_dirs = DEFAULT_EXCLUDE_DIRS
        
    # 场景 A: 多路径直接压缩模式（直接传入了多个具体的子文件夹）
    if len(args.src_dirs) > 1:
        print(f"{GREEN}{BOLD}>>> 检测到传入多个具体目录，启动【高并发多目录并行压缩】模式...{RESET}\n")
        print(f"待打包文件夹数: {len(args.src_dirs)}")
        print(f"最大线程数: {args.threads}")
        print("-" * 60)
        
        from concurrent.futures import ThreadPoolExecutor, as_completed
        from core import zip_directory
        
        # 确定 ZIP 文件保存的目标输出目录
        if args.output:
            out_path = Path(args.output).resolve()
            out_path.mkdir(parents=True, exist_ok=True)
        else:
            out_path = None
            
        task_results = []
        with ThreadPoolExecutor(max_workers=args.threads) as executor:
            future_to_dir = {}
            for path_str in args.src_dirs:
                subdir_path = Path(path_str).resolve()
                if not subdir_path.exists() or not subdir_path.is_dir():
                    print(f"{RED}× 错误: 传入的路径不存在或非目录，跳过: {path_str}{RESET}")
                    continue
                    
                target_out = out_path if out_path else subdir_path.parent
                zip_filepath = target_out / f"{subdir_path.name}.zip"
                
                print(f"  [提交任务] 正在多核并行压缩: '{subdir_path.name}' -> {zip_filepath}")
                future = executor.submit(zip_directory, subdir_path, zip_filepath, exclude_dirs, terminal_log)
                future_to_dir[future] = subdir_path.name
                
            for future in as_completed(future_to_dir):
                d_name = future_to_dir[future]
                try:
                    res = future.result()
                    task_results.append(res)
                    if res["success"]:
                        print(f"{GREEN}{BOLD}√ {res['message']}{RESET}")
                    else:
                        print(f"{RED}{BOLD}× {res['message']} | 原因: {res['error']}{RESET}")
                except Exception as exc:
                    print(f"{RED}{BOLD}× 严重异常: 压缩 '{d_name}' 时抛出未捕获错误: {exc}{RESET}")
                    task_results.append({
                        "success": False,
                        "message": f"目录 '{d_name}' 线程崩溃",
                        "error": str(exc)
                    })
                    
        success_count = sum(1 for r in task_results if r["success"])
        res = {
            "success": True,
            "message": f"多目录批量并行压缩完成。成功: {success_count}/{len(task_results)}"
        }
        
    # 场景 B: 单路径传入模式（兼容原逻辑）
    else:
        src_path = Path(args.src_dirs[0]).resolve()
        if not src_path.exists():
            print(f"{RED}错误: 输入的源路径不存在: {args.src_dirs[0]}{RESET}")
            sys.exit(1)
            
        if args.mode == "batch":
            print(f"{GREEN}{BOLD}>>> 启动【批量子目录】并行压缩控制台...{RESET}\n")
            res = batch_zip_directories(
                parent_dir=str(src_path),
                output_dir=args.output,
                exclude_dirs=exclude_dirs,
                max_workers=args.threads,
                log_callback=terminal_log
            )
        else:
            # single 模式
            if args.output:
                zip_filepath = args.output
            else:
                zip_filepath = str(src_path.parent / f"{src_path.name}.zip")
                
            print(f"{GREEN}{BOLD}>>> 启动【单个打包】合并压缩控制台...{RESET}\n")
            res = zip_single_full_package(
                src_dir=str(src_path),
                zip_filepath=zip_filepath,
                exclude_dirs=exclude_dirs,
                log_callback=terminal_log
            )
        
    print("\n" + "=" * 60)
    if res["success"]:
        print(f"{GREEN}{BOLD}🎉 执行完毕: {res['message']}{RESET}")
    else:
        print(f"{RED}{BOLD}❌ 执行失败: {res['message']} | 错误详情: {res['error']}{RESET}")
    print("=" * 60)

if __name__ == "__main__":
    main()
