# ============================================================
# 视图模块导入 - 导入各个功能模块的注册函数
# ============================================================

# 导入系统模块的蓝图注册函数（用户、角色、权限、部门、日志等）
from applications.view.system import register_system_bps

# 导入任务调度模块的蓝图注册函数（定时任务、执行日志等）
from applications.view.mission import register_mission_bps

# 导入文件管理模块的蓝图注册函数（文件上传、下载等）
from applications.view.file import register_file_bps

# 导入插件广播执行函数（用于触发所有插件的初始化事件）
from applications.extensions.init_plugins import broadcast_execute


# ============================================================
# 蓝图初始化函数 - 将所有功能模块注册到 Flask 应用
# ============================================================

def init_bps(app):
    """
    初始化并注册所有功能模块的蓝图（Blueprint）
    
    参数:
        app: Flask 应用实例
    
    作用:
        将系统管理、任务调度、文件管理等功能模块的路由注册到主应用
        并触发所有插件的初始化事件
    """
    
    # 注册系统管理模块的蓝图
    # 包含: 用户管理、角色管理、权限管理、部门管理、操作日志等
    register_system_bps(app)
    
    # 注册任务调度模块的蓝图
    # 包含: 定时任务、任务模板、任务执行日志等
    register_mission_bps(app)
    
    # 注册文件管理模块的蓝图
    # 包含: 文件上传、文件下载、文件仓库等
    register_file_bps(app)
    
    # 触发所有插件的 'event_init' 事件
    # 让插件有机会在应用启动时执行初始化逻辑
    broadcast_execute(app, 'event_init')
