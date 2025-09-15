"""
System API Module
Provides endpoints for getting local system information
"""

import psutil
import os
from flask import Blueprint, jsonify

system_bp = Blueprint('system', __name__)

@system_bp.route('/api/system/info')
def system_info():
    """
    Get local system information including CPU, memory, and disk usage
    
    Returns:
        JSON: System information with CPU, memory, disk, and top processes
    """
    try:
        # Get CPU information
        cpu_percent = psutil.cpu_percent(interval=1)
        cpu_count = psutil.cpu_count()
        
        # Get memory information
        memory = psutil.virtual_memory()
        
        # Get top processes by CPU and memory usage
        processes = []
        for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
            try:
                processes.append(proc.info)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        
        # Sort by CPU usage (descending)
        top_cpu_processes = sorted(processes, key=lambda x: x['cpu_percent'] or 0, reverse=True)[:5]
        
        # Sort by memory usage (descending)
        top_memory_processes = sorted(processes, key=lambda x: x['memory_percent'] or 0, reverse=True)[:5]
        
        # Get disk information
        disks = []
        for partition in psutil.disk_partitions():
            # 跳过一些特殊的文件系统类型，特别是在WSL环境中
            if partition.fstype in ['tmpfs', 'rootfs', 'selinuxfs', 'autofs', 'rpc_pipefs', 
                                   'rpc_pipefs', 'none', 'devpts', 'sysfs', 'debugfs', 'lo']:
                continue
                
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                # 只有当磁盘使用量大于0时才添加
                if usage.total > 0:
                    disks.append({
                        'device': partition.device,
                        'mountpoint': partition.mountpoint,
                        'total': usage.total,
                        'used': usage.used,
                        'free': usage.free,
                        'percent': (usage.used / usage.total) * 100 if usage.total > 0 else 0
                    })
            except (PermissionError, OSError):
                # Skip partitions that can't be accessed
                continue
        
        return jsonify({
            'success': True,
            'cpu': {
                'percent': cpu_percent,
                'count': cpu_count
            },
            'memory': {
                'total': memory.total,
                'available': memory.available,
                'used': memory.used,
                'free': memory.free,
                'percent': memory.percent
            },
            'disks': disks,
            'top_processes': {
                'cpu': top_cpu_processes,
                'memory': top_memory_processes
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500