"""
Script API
Provides endpoints for managing Python scripts
"""

import os
import sys
import subprocess
import json
from flask import Blueprint, request, jsonify
from app.utils.process_manager import get_all_python_scripts, capture_process_output
from app.models.process_logger import ProcessLogger
from app.utils.config_loader import load_monitor_config
from datetime import datetime

script_bp = Blueprint('script', __name__)

# Global store for process loggers
from app.api.process_api import process_loggers


def get_file_tree(base_path):
    """
    获取指定路径下的文件树结构
    """
    if not os.path.exists(base_path):
        raise FileNotFoundError(f"Path {base_path} does not exist")
    
    if not os.path.isdir(base_path):
        raise NotADirectoryError(f"Path {base_path} is not a directory")
    
    file_tree = []
    
    try:
        for item in os.listdir(base_path):
            # 跳过隐藏文件
            if item.startswith('.'):
                continue
                
            item_path = os.path.join(base_path, item)
            if os.path.isdir(item_path):
                file_tree.append({
                    'name': item,
                    'type': 'folder',
                    'path': item_path,
                    'children': get_file_tree(item_path)
                })
            else:
                file_tree.append({
                    'name': item,
                    'type': 'file',
                    'path': item_path
                })
    except PermissionError as e:
        # 记录权限错误但不中断整个过程
        print(f"Permission denied accessing {item_path}: {str(e)}")
        pass
    except Exception as e:
        # 记录其他错误但不中断整个过程
        print(f"Error accessing {item_path}: {str(e)}")
        pass
    
    # 按文件夹和文件名排序
    file_tree.sort(key=lambda x: (x['type'] == 'file', x['name'].lower()))
    return file_tree


def get_base_path(app):
    """
    从配置文件中获取基础路径，如果没有配置则使用默认路径
    """
    config = load_monitor_config(app)
    monitor_paths = config.get("monitor_paths", [])
    
    # 使用配置的第一个路径，如果没有配置则使用默认路径
    if monitor_paths:
        base_path = monitor_paths[0]
        # 转换为绝对路径
        base_path = os.path.abspath(base_path)
    else:
        # 默认路径（适用于WSL环境）
        base_path = "/mnt/d/shell/dns/207/main"
    
    return base_path


@script_bp.route('/api/files')
def api_files():
    """
    API endpoint to get file tree
    """
    from flask import request
    from app import create_app
    app, _ = create_app()
    
    try:
        # 获取基础路径
        base_path = get_base_path(app)
        
        print(f"获取文件列表，基础路径: {base_path}")
        
        if not os.path.exists(base_path):
            return jsonify({'error': f'Path {base_path} does not exist'}), 404
        
        if not os.path.isdir(base_path):
            return jsonify({'error': f'Path {base_path} is not a directory'}), 400
        
        files = get_file_tree(base_path)
        return jsonify({'files': files})
    except Exception as e:
        print(f"获取文件列表失败: {str(e)}")
        return jsonify({'error': f'Failed to get file list: {str(e)}'}), 500


@script_bp.route('/api/files/content')
def api_file_content():
    """
    API endpoint to get file content
    """
    from flask import request
    from app import create_app
    app, _ = create_app()
    
    file_path = request.args.get('path')
    
    if not file_path:
        return jsonify({'error': 'File path is required'}), 400
    
    # 获取基础路径
    base_path = get_base_path(app)
    
    # 验证路径是否在指定目录下
    try:
        # 规范化路径
        file_path = os.path.normpath(file_path)
        base_path = os.path.normpath(base_path)
        
        # 检查文件是否在基础路径下
        if not file_path.startswith(base_path):
            return jsonify({'error': 'Access denied'}), 403
            
        # 获取相对路径检查
        relative_path = os.path.relpath(file_path, base_path)
        if relative_path.startswith('..') or relative_path.startswith(os.path.sep):
            return jsonify({'error': 'Access denied'}), 403
    except ValueError:
        return jsonify({'error': 'Invalid path'}), 400
    
    if not os.path.exists(file_path):
        return jsonify({'error': 'File not found'}), 404
    
    if not os.path.isfile(file_path):
        return jsonify({'error': 'Path is not a file'}), 400
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        return jsonify({'content': content})
    except UnicodeDecodeError:
        return jsonify({'error': 'File is not a text file'}), 400
    except PermissionError:
        return jsonify({'error': 'Permission denied'}), 403
    except Exception as e:
        return jsonify({'error': f'Failed to read file: {str(e)}'}), 500


@script_bp.route('/api/files/save', methods=['POST'])
def api_save_file():
    """
    API endpoint to save file content
    """
    from flask import request
    from app import create_app
    app, _ = create_app()
    
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Invalid JSON data'}), 400
            
        file_path = data.get('path')
        content = data.get('content')
        
        if not file_path:
            return jsonify({'error': 'File path is required'}), 400
        
        if content is None:
            return jsonify({'error': 'Content is required'}), 400
        
        # 获取基础路径
        base_path = get_base_path(app)
        
        # 验证路径是否在指定目录下
        try:
            # 规范化路径
            file_path = os.path.normpath(file_path)
            base_path = os.path.normpath(base_path)
            
            # 检查文件是否在基础路径下
            if not file_path.startswith(base_path):
                return jsonify({'error': 'Access denied'}), 403
                
            # 获取相对路径检查
            relative_path = os.path.relpath(file_path, base_path)
            if relative_path.startswith('..') or relative_path.startswith(os.path.sep):
                return jsonify({'error': 'Access denied'}), 403
        except ValueError:
            return jsonify({'error': 'Invalid path'}), 400
        
        # 确保父目录存在
        parent_dir = os.path.dirname(file_path)
        if not os.path.exists(parent_dir):
            os.makedirs(parent_dir)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return jsonify({'success': True})
    except PermissionError:
        return jsonify({'error': 'Permission denied'}), 403
    except Exception as e:
        return jsonify({'error': f'Failed to save file: {str(e)}'}), 500


@script_bp.route('/api/scripts')
def api_scripts():
    """
    API endpoint to get all Python scripts
    """
    from app import create_app
    app, _ = create_app()
    return jsonify(get_all_python_scripts(app))


@script_bp.route('/api/start', methods=['POST'])
def start_script():
    """
    Start a Python script
    """
    from app import create_app
    app, _ = create_app()
    BASE_DIR = app.config['BASE_DIR']
    LOGS_DIR = app.config['LOGS_DIR']
    
    data = request.get_json()
    script_path = data.get('script_path')
    
    if not script_path:
        return jsonify({'error': 'Script path is required'}), 400
    
    # 验证脚本路径是否在监控路径中
    config = load_monitor_config(app)
    monitor_paths = config.get("monitor_paths", ["."])
    
    is_valid_path = False
    for path in monitor_paths:
        if not os.path.isabs(path):
            full_path = os.path.abspath(os.path.join(BASE_DIR, path))
        else:
            full_path = os.path.abspath(path)
            
        # 检查脚本是否在监控路径下
        if os.path.commonpath([full_path, script_path]) == full_path:
            is_valid_path = True
            break
    
    if not is_valid_path:
        return jsonify({'error': 'Script path is not in monitored paths'}), 400
    
    if not os.path.exists(script_path):
        return jsonify({'error': f'Script {script_path} not found'}), 404
    
    try:
        script_name = os.path.basename(script_path)
        script_dir = os.path.dirname(script_path)
        
        # Create log file for this process
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        log_filename = f"{os.path.splitext(script_name)[0]}_{timestamp}.log"
        log_file_path = os.path.join(LOGS_DIR, log_filename)
        
        # Start the script as a subprocess
        # 使用preexec_fn=os.setsid确保子进程有独立的进程组
        process = subprocess.Popen([sys.executable, script_path], 
                                 stdout=subprocess.PIPE, 
                                 stderr=subprocess.PIPE,
                                 cwd=script_dir,
                                 preexec_fn=os.setsid)
        
        # Give process time to start
        import time
        time.sleep(0.5)
        
        # Create logger for this process
        proc_logger = ProcessLogger(process.pid, log_file_path)
        process_loggers[process.pid] = proc_logger
        
        # Start capturing output
        capture_process_output(process, proc_logger)
        
        return jsonify({
            'success': True,
            'message': f'Script {script_name} started with PID {process.pid}',
            'pid': process.pid
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500