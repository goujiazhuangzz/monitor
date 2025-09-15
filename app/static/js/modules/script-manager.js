// 文件管理模块
class FileManagerModule {
    constructor() {
        this.currentFilePath = null;
        this.isEditing = false;
        this.initialized = false;
        this.expandedFolders = new Set(); // 记录展开的文件夹路径
        this.editor = null; // CodeMirror编辑器实例
        this.lastLoadedFile = null; // 记录最后加载的文件路径，避免重复加载
        this.fileLoadTimeout = null; // 文件加载防抖定时器
    }

    // 初始化文件管理模块
    init() {
        if (this.initialized) {
            console.log('文件管理模块已初始化，跳过重复初始化');
            return;
        }

        console.log('初始化文件管理模块...');
        this.bindEvents();
        this.initialized = true;
        
        // 获取初始文件列表
        console.log('获取初始文件列表');
        this.loadFileList();
    }

    // 绑定事件
    bindEvents() {
        console.log('绑定文件管理模块事件...');
        
        // 刷新按钮事件
        var refreshBtn = document.getElementById('refreshFileListBtn');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', function() {
                console.log('点击刷新按钮');
                this.loadFileList();
            }.bind(this));
        } else {
            console.warn('未找到刷新按钮');
        }
        
        // 保存按钮事件
        var saveBtn = document.getElementById('saveFileBtn');
        if (saveBtn) {
            saveBtn.addEventListener('click', function() {
                console.log('点击保存按钮');
                this.saveFile();
            }.bind(this));
        } else {
            console.warn('未找到保存按钮');
        }
        
        // 初始化CodeMirror编辑器
        this.initCodeMirror();
    }
    
    // 初始化CodeMirror编辑器
    initCodeMirror() {
        var textarea = document.getElementById('fileContent');
        if (!textarea) {
            console.warn('未找到文件内容区域');
            return;
        }
        
        // 延迟初始化CodeMirror，确保DOM完全加载
        setTimeout(function() {
            try {
                this.editor = CodeMirror.fromTextArea(textarea, {
                    lineNumbers: true,
                    theme: 'material',
                    mode: 'text/plain',
                    readOnly: true,
                    viewportMargin: Infinity,
                    lineWrapping: true
                });
                
                // 监听编辑器内容变化
                this.editor.on('change', function() {
                    this.isEditing = true;
                    this.updateSaveButtonState();
                }.bind(this));
                
                console.log('CodeMirror编辑器初始化成功');
            } catch (e) {
                console.error('CodeMirror初始化失败:', e);
            }
        }.bind(this), 100);
    }

    // 加载文件列表
    loadFileList() {
        console.log('加载文件列表...');
        var fileTree = document.getElementById('fileTree');
        if (!fileTree) {
            console.error('未找到文件树容器');
            return;
        }

        // 显示加载状态
        fileTree.innerHTML = '<div class="loading">加载中...</div>';

        fetch('/api/files')
            .then(function(response) {
                if (response.status === 401) {
                    window.location.href = '/login';
                    return;
                }
                return response.json();
            })
            .then(function(data) {
                console.log('收到文件列表数据:', data);
                
                if (data.error) {
                    fileTree.innerHTML = '<div class="error-message">错误: ' + data.error + '</div>';
                    return;
                }
                
                if (!data.files || data.files.length === 0) {
                    fileTree.innerHTML = '<div class="empty-message">目录为空</div>';
                    return;
                }
                
                this.renderFileTree(data.files);
            }.bind(this))
            .catch(function(error) {
                console.error('加载文件列表失败:', error);
                fileTree.innerHTML = '<div class="error-message">加载文件列表失败: ' + error.message + '</div>';
            });
    }

    // 渲染文件树
    renderFileTree(files) {
        var fileTree = document.getElementById('fileTree');
        if (!fileTree) return;

        if (!files || files.length === 0) {
            fileTree.innerHTML = '<div class="empty-message">目录为空</div>';
            return;
        }

        var html = '<div class="file-tree-content">';
        var renderItems = function(items, level) {
            if (level === undefined) level = 0;
            items.forEach(function(item) {
                var hasChildren = item.children && item.children.length > 0;
                var isExpanded = this.expandedFolders.has(item.path);
                var indent = '';
                for (var i = 0; i < level * 4; i++) {
                    indent += '&nbsp;';
                }
                var icon = item.type === 'folder' ? (hasChildren ? (isExpanded ? '📂' : '📁') : '📁') : '📄';
                var toggleIcon = item.type === 'folder' && hasChildren ? (isExpanded ? '▼' : '▶') : '';
                
                html += '<div class="file-item ' + item.type + '" data-path="' + item.path + '" data-has-children="' + hasChildren + '">' +
                    '<span class="file-toggle">' + toggleIcon + '</span>' +
                    '<span class="file-indent">' + indent + '</span>' +
                    '<span class="file-icon">' + icon + '</span>' +
                    '<span class="file-name">' + item.name + '</span>' +
                    '</div>';
                
                if (hasChildren && isExpanded) {
                    html += '<div class="file-children" data-parent="' + item.path + '">';
                    renderItems.call(this, item.children, level + 1);
                    html += '</div>';
                }
            }.bind(this));
        }.bind(this);
        
        renderItems(files);
        html += '</div>';
        fileTree.innerHTML = html;

        // 绑定文件项点击事件
        var fileItems = fileTree.querySelectorAll('.file-item');
        for (var i = 0; i < fileItems.length; i++) {
            var item = fileItems[i];
            var path = item.getAttribute('data-path');
            var hasChildren = item.getAttribute('data-has-children') === 'true';
            
            if (hasChildren) {
                item.addEventListener('click', function(e) {
                    e.stopPropagation();
                    var path = this.getAttribute('data-path');
                    var module = fileManagerModule; // 使用全局实例
                    module.toggleFolder(path, this);
                });
            } else {
                item.addEventListener('click', function(e) {
                    e.stopPropagation();
                    var path = this.getAttribute('data-path');
                    var module = fileManagerModule; // 使用全局实例
                    // 防止重复加载同一文件
                    if (module.lastLoadedFile !== path) {
                        module.loadFileContent(path);
                    } else {
                        console.log('文件已加载，跳过重复请求:', path);
                    }
                });
            }
        }
    }

    // 切换文件夹展开/折叠状态
    toggleFolder(folderPath, element) {
        console.log('切换文件夹状态:', folderPath);
        
        if (this.expandedFolders.has(folderPath)) {
            // 折叠文件夹
            this.expandedFolders.delete(folderPath);
            var children = document.querySelector('.file-children[data-parent="' + folderPath + '"]');
            if (children) {
                children.remove();
            }
            
            // 更新图标
            var toggleIcon = element.querySelector('.file-toggle');
            var fileIcon = element.querySelector('.file-icon');
            if (toggleIcon) toggleIcon.textContent = '▶';
            if (fileIcon) fileIcon.textContent = '📁';
        } else {
            // 展开文件夹
            this.expandedFolders.add(folderPath);
            
            // 更新图标
            var toggleIcon = element.querySelector('.file-toggle');
            var fileIcon = element.querySelector('.file-icon');
            if (toggleIcon) toggleIcon.textContent = '▼';
            if (fileIcon) fileIcon.textContent = '📂';
            
            // 注意：这里我们不重新加载整个文件列表，而是只展开当前文件夹
            // 如果需要加载子目录内容，应该在这里添加相关逻辑
        }
    }

    // 刷新文件树显示
    refreshFileTree() {
        // 重新加载文件列表以更新显示
        this.loadFileList();
    }

    // 加载文件内容（带防抖功能）
    loadFileContent(filePath) {
        // 清除之前的定时器
        if (this.fileLoadTimeout) {
            clearTimeout(this.fileLoadTimeout);
        }
        
        // 设置新的防抖定时器
        this.fileLoadTimeout = setTimeout(function() {
            this._loadFileContent(filePath);
        }.bind(this), 100);
    }

    // 实际加载文件内容的方法
    _loadFileContent(filePath) {
        console.log('加载文件内容:', filePath);
        var currentFileName = document.getElementById('currentFileName');
        
        if (!currentFileName) {
            console.error('未找到文件名显示区域');
            return;
        }

        // 显示加载状态
        if (this.editor) {
            this.editor.setValue('加载中...');
        }
        currentFileName.textContent = '正在加载: ' + filePath.split('/').pop();

        fetch('/api/files/content?path=' + encodeURIComponent(filePath))
            .then(function(response) {
                return response.json();
            })
            .then(function(data) {
                // 记录最后加载的文件路径
                this.lastLoadedFile = filePath;
                
                if (data.error) {
                    if (this.editor) {
                        this.editor.setValue('错误: ' + data.error);
                    }
                    currentFileName.textContent = '选择一个文件以查看内容';
                    return;
                }
                
                // 更新当前文件路径
                this.currentFilePath = filePath;
                
                // 根据文件扩展名设置编辑器模式
                var extension = filePath.split('.').pop().toLowerCase();
                var mode = 'text/plain';
                
                switch (extension) {
                    case 'py':
                        mode = 'text/x-python';
                        break;
                    case 'sh':
                        mode = 'text/x-sh';
                        break;
                    case 'js':
                    case 'json':
                        mode = 'text/javascript';
                        break;
                    case 'yml':
                    case 'yaml':
                        mode = 'text/x-yaml';
                        break;
                    default:
                        mode = 'text/plain';
                }
                
                // 显示文件内容
                if (this.editor) {
                    this.editor.setOption('mode', mode);
                    this.editor.setValue(data.content);
                    this.editor.setOption('readOnly', false);
                }
                currentFileName.textContent = filePath.split('/').pop();
                
                // 显示保存按钮
                var saveBtn = document.getElementById('saveFileBtn');
                if (saveBtn) {
                    saveBtn.style.display = 'inline-block';
                }
                
                // 重置编辑状态
                this.isEditing = false;
                this.updateSaveButtonState();
            }.bind(this))
            .catch(function(error) {
                console.error('加载文件内容失败:', error);
                // 清除加载记录，允许重新尝试
                this.lastLoadedFile = null;
                
                if (this.editor) {
                    this.editor.setValue('加载文件内容失败: ' + error.message);
                }
                currentFileName.textContent = '选择一个文件以查看内容';
            }.bind(this));
    }

    // 保存文件
    saveFile() {
        if (!this.currentFilePath) {
            console.warn('没有选中的文件');
            showNotification('没有选中的文件', 'error');
            return;
        }

        if (!this.editor) {
            console.error('未找到编辑器');
            showNotification('无法获取文件内容', 'error');
            return;
        }

        var content = this.editor.getValue();
        var saveBtn = document.getElementById('saveFileBtn');
        
        // 显示保存状态
        if (saveBtn) {
            saveBtn.textContent = '保存中...';
            saveBtn.disabled = true;
        }

        fetch('/api/files/save', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                path: this.currentFilePath,
                content: content
            })
        })
        .then(function(response) {
            return response.json();
        })
        .then(function(data) {
            if (data.success) {
                showNotification('文件保存成功', 'success');
                this.isEditing = false;
                this.updateSaveButtonState();
            } else {
                showNotification('保存失败: ' + data.error, 'error');
            }
        }.bind(this))
        .catch(function(error) {
            console.error('保存文件失败:', error);
            showNotification('保存文件时出错: ' + error.message, 'error');
        })
        .finally(function() {
            // 恢复保存按钮状态
            if (saveBtn) {
                saveBtn.textContent = '保存';
                saveBtn.disabled = false;
            }
        });
    }

    // 更新保存按钮状态
    updateSaveButtonState() {
        var saveBtn = document.getElementById('saveFileBtn');
        if (saveBtn) {
            if (this.isEditing) {
                saveBtn.textContent = '保存*';
            } else {
                saveBtn.textContent = '保存';
            }
        }
    }
}

// 创建文件管理模块实例
var fileManagerModule = new FileManagerModule();
console.log('文件管理模块实例已创建');

// DOM加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    console.log('DOM加载完成，初始化文件管理模块');
    setTimeout(function() {
        fileManagerModule.init();
    }, 100);
});