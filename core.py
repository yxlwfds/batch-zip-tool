import os
import time
import zipfile
from pathlib import Path
from typing import Optional, Set, Dict, Any, Callable
from concurrent.futures import ThreadPoolExecutor, as_completed

# 默认需要排除的目录
DEFAULT_EXCLUDE_DIRS = {'.venv', 'node_modules', 'dist', '__pycache__', '.idea', '.vscode'}

def zip_directory(
    src_dir: Path, 
    zip_filepath: Path, 
    exclude_dirs: Set[str], 
    log_callback: Optional[Callable[[str], None]] = None
) -> Dict[str, Any]:
    """
    压缩单个目录为 .zip 文件，并排除指定的目录或其子目录。
    返回值规范：统一返回字典，不管正常还是异常包含相同字段，无值设为空。
    """
    result = {
        "success": False,
        "message": "",
        "zip_path": "",
        "error": ""
    }
    
    def log(msg: str):
        if log_callback:
            log_callback(msg)
            
    try:
        src_dir = Path(src_dir).resolve()
        zip_filepath = Path(zip_filepath).resolve()
        
        zip_filepath.parent.mkdir(parents=True, exist_ok=True)
        start_time = time.time()
        file_count = 0
        
        with zipfile.ZipFile(zip_filepath, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for dirpath, dirnames, filenames in os.walk(src_dir):
                # 过滤子目录（原地修改 dirnames 控制 os.walk 的递归深度）
                original_dirs = list(dirnames)
                dirnames[:] = [d for d in dirnames if d not in exclude_dirs]
                
                # 记录被排除的子目录
                excluded = set(original_dirs) - set(dirnames)
                if excluded and log_callback:
                    log(f"  [{src_dir.name}] 排除目录: {', '.join(excluded)} (在 {os.path.relpath(dirpath, src_dir)} 路径下)")
                
                for filename in filenames:
                    file_path = Path(dirpath) / filename
                    
                    # 避免自打包
                    if file_path.resolve() == zip_filepath.resolve():
                        continue
                    
                    # 保留顶级目录，解包后会释放到顶级目录下，格式统一
                    arcname = file_path.relative_to(src_dir.parent)
                    zipf.write(file_path, arcname)
                    file_count += 1
                    
        elapsed_time = round(time.time() - start_time, 2)
        result["success"] = True
        result["message"] = f"成功压缩 '{src_dir.name}'，共打包 {file_count} 个文件，耗时 {elapsed_time} 秒。"
        result["zip_path"] = str(zip_filepath)
        result["error"] = ""
        
    except Exception as e:
        result["success"] = False
        result["message"] = f"压缩 '{src_dir.name}' 失败。"
        result["zip_path"] = ""
        result["error"] = str(e)
        
    return result


def batch_zip_directories(
    parent_dir: str,
    output_dir: Optional[str] = None,
    exclude_dirs: Optional[Set[str]] = None,
    max_workers: int = 4,
    log_callback: Optional[Callable[[str], None]] = None,
    progress_callback: Optional[Callable[[int, int], None]] = None
) -> Dict[str, Any]:
    """
    使用多线程（在 Python 3.13t 下充分发挥自由线程优势）批量压缩一阶子目录。
    返回值规范：统一返回字典，不管正常还是异常包含相同字段，无值设为空。
    """
    result = {
        "success": False,
        "message": "",
        "results": [],
        "error": ""
    }
    
    def log(msg: str):
        if log_callback:
            log_callback(msg)
            
    try:
        if exclude_dirs is None:
            exclude_dirs = DEFAULT_EXCLUDE_DIRS
            
        parent_path = Path(parent_dir).resolve()
        if not parent_path.exists() or not parent_path.is_dir():
            result["success"] = False
            result["message"] = f"父目录不存在或非目录: {parent_dir}"
            result["results"] = []
            result["error"] = "DirectoryNotFound"
            return result
            
        if output_dir is None:
            out_path = parent_path
        else:
            out_path = Path(output_dir).resolve()
            out_path.mkdir(parents=True, exist_ok=True)
            
        # 寻找所有一阶子目录（排除被屏蔽的目录）
        subdirs = [d for d in parent_path.iterdir() if d.is_dir() and d.name not in exclude_dirs]
        
        if not subdirs:
            result["success"] = True
            result["message"] = "未找到符合压缩条件的子目录。"
            result["results"] = []
            result["error"] = ""
            log("未找到可压缩的子目录。")
            return result
            
        total_tasks = len(subdirs)
        log(f"找到 {total_tasks} 个子目录准备打包。")
        log(f"并行最大工作线程 (Free-Threaded 优势)：{max_workers}")
        log(f"排除名单: {', '.join(exclude_dirs)}")
        log("-" * 60)
        
        task_results = []
        completed_tasks = 0
        
        # 使用 ThreadPoolExecutor。在 Python 3.13t（Free-threaded）模式下，
        # zlib 压缩这类 CPU 密集的计算将被多核并发运行，无 GIL 锁限制。
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # 提交所有子目录打包任务
            future_to_subdir = {}
            for subdir in subdirs:
                zip_filename = f"{subdir.name}.zip"
                zip_filepath = out_path / zip_filename
                
                log(f"  [提交任务] 子目录 '{subdir.name}' 准备并行压缩...")
                future = executor.submit(zip_directory, subdir, zip_filepath, exclude_dirs, log_callback)
                future_to_subdir[future] = subdir.name
                
            # 随着线程任务完成，更新进度和状态
            for future in as_completed(future_to_subdir):
                subdir_name = future_to_subdir[future]
                try:
                    res = future.result()
                    task_results.append(res)
                    if res["success"]:
                        log(f"[完成] √ {res['message']}")
                    else:
                        log(f"[失败] × {res['message']} | 错误原因: {res['error']}")
                except Exception as exc:
                    log(f"[异常] × 子目录 '{subdir_name}' 在子线程中抛出未捕获异常: {exc}")
                    task_results.append({
                        "success": False,
                        "message": f"子目录 '{subdir_name}' 线程异常崩溃。",
                        "zip_path": "",
                        "error": str(exc)
                    })
                    
                completed_tasks += 1
                if progress_callback:
                    progress_callback(completed_tasks, total_tasks)
                    
        success_count = sum(1 for r in task_results if r["success"])
        result["success"] = True
        result["message"] = f"批量压缩完成。成功: {success_count}/{len(task_results)}"
        result["results"] = task_results
        result["error"] = ""
        log("\n==================== 批量压缩结束 ====================")
        log(f"总任务数: {len(task_results)} | 成功: {success_count} | 失败: {len(task_results) - success_count}")
        
    except Exception as e:
        result["success"] = False
        result["message"] = "批量压缩调度中发生意外错误。"
        result["results"] = []
        result["error"] = str(e)
        log(f"[重大错误] 压缩调度器异常: {e}")
        
    return result


def zip_single_full_package(
    src_dir: str,
    zip_filepath: str,
    exclude_dirs: Optional[Set[str]] = None,
    log_callback: Optional[Callable[[str], None]] = None,
    progress_callback: Optional[Callable[[int, int], None]] = None
) -> Dict[str, Any]:
    """
    将整个源目录打包压缩为单一的完整 .zip 文件，并提供高精度的文件级压缩进度。
    返回值规范：统一返回字典，不管正常还是异常包含相同字段，无值设为空。
    """
    result = {
        "success": False,
        "message": "",
        "zip_path": "",
        "error": ""
    }
    
    def log(msg: str):
        if log_callback:
            log_callback(msg)
            
    try:
        if exclude_dirs is None:
            exclude_dirs = DEFAULT_EXCLUDE_DIRS
            
        src_path = Path(src_dir).resolve()
        zip_path = Path(zip_filepath).resolve()
        
        if not src_path.exists() or not src_path.is_dir():
            result["success"] = False
            result["message"] = f"源目录不存在或非目录: {src_dir}"
            result["zip_path"] = ""
            result["error"] = "DirectoryNotFound"
            return result
            
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        
        log(f"开始合并全量压缩源目录: {src_path}")
        log(f"生成完整压缩包: {zip_path}")
        log(f"排除名单: {', '.join(exclude_dirs)}")
        log("正在扫描并计算文件总数，请稍候...")
        
        start_time = time.time()
        
        # 1. 预扫描：计算不被排除的所有文件总数并构建有效列表
        total_files = 0
        valid_files_list = []
        
        for dirpath, dirnames, filenames in os.walk(src_path):
            # 过滤子目录以防进入
            dirnames[:] = [d for d in dirnames if d not in exclude_dirs]
            
            for filename in filenames:
                file_path = Path(dirpath) / filename
                # 避免自打包
                if file_path.resolve() == zip_path.resolve():
                    continue
                valid_files_list.append(file_path)
                total_files += 1
                
        log(f"扫描完成。共找到 {total_files} 个待打包的文件。")
        log("-" * 60)
        
        if total_files == 0:
            result["success"] = True
            result["message"] = "没有找到任何可以打包的有效文件。"
            result["zip_path"] = ""
            result["error"] = ""
            log("未发现有效文件。")
            return result
            
        # 2. 真实打包，并实时回传高精度进度
        current_count = 0
        last_pct = -1
        
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for file_path in valid_files_list:
                # 相对路径：保留源文件夹本身作为压缩包内的根目录
                arcname = file_path.relative_to(src_path.parent)
                zipf.write(file_path, arcname)
                
                current_count += 1
                
                # 降低 log 回调的频率，以防打印日志过多导致 GUI 渲染卡顿（每隔 1% 阈值更新一次日志）
                pct = int((current_count / total_files) * 100)
                if pct != last_pct:
                    last_pct = pct
                    log(f"  [压缩中] 进度: {pct}% ({current_count}/{total_files}) | 打包中: {file_path.name}")
                
                if progress_callback:
                    progress_callback(current_count, total_files)
                    
        elapsed_time = round(time.time() - start_time, 2)
        result["success"] = True
        result["message"] = f"打包单一完整压缩包成功！共包含 {total_files} 个文件，耗时 {elapsed_time} 秒。"
        result["zip_path"] = str(zip_path)
        result["error"] = ""
        log("\n==================== 单包压缩结束 ====================")
        log(f"压缩包位置: {zip_path}")
        log(f"总文件数: {total_files} | 耗时: {elapsed_time} 秒")
        
    except Exception as e:
        result["success"] = False
        result["message"] = "打包单一完整包时发生意外错误。"
        result["zip_path"] = ""
        result["error"] = str(e)
        log(f"[重大错误] 单包压缩异常: {e}")
        
    return result
