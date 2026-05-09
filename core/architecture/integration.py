"""
架构组件集成模块
演示依赖注入容器、事件总线和配置管理器的协同工作
"""

from typing import Optional
import logging
from .service_container import ServiceContainer
from .event_bus import EventBus, Event, get_global_event_bus
from .config_manager import EnhancedConfigManager, SystemConfig


class ArchitectureManager:
    """架构管理器 - 统一管理核心架构组件"""
    
    def __init__(self, config_path: str = "config.yaml"):
        """初始化架构管理器
        
        Args:
            config_path: 配置文件路径
        """
        self.logger = logging.getLogger(__name__)
        
        # 初始化核心组件
        self.config_manager = EnhancedConfigManager(
            config_path=config_path,
            config_model=SystemConfig,
            enable_hot_reload=True
        )
        
        self.event_bus = EventBus(enable_history=True)
        self.service_container = ServiceContainer()
        
        # 注册核心服务
        self._register_core_services()
        
        # 设置事件监听
        self._setup_event_listeners()
        
        self.logger.info("架构管理器初始化完成")
    
    def _register_core_services(self) -> None:
        """注册核心服务到依赖注入容器"""
        # 注册配置管理器
        self.service_container.register_instance("config_manager", self.config_manager)
        
        # 注册事件总线
        self.service_container.register_instance("event_bus", self.event_bus)
        
        # 注册服务容器自身
        self.service_container.register_instance("service_container", self.service_container)
        
        # 注册配置对象
        config = self.config_manager.get_config()
        self.service_container.register_instance("config", config)
        
        self.logger.info("核心服务注册完成")
    
    def _setup_event_listeners(self) -> None:
        """设置事件监听器"""
        # 监听配置变化事件
        self.config_manager.add_change_callback(self._on_config_changed)
        
        # 监听系统事件
        self.event_bus.subscribe("system.startup", self._on_system_startup)
        self.event_bus.subscribe("system.shutdown", self._on_system_shutdown)
        
        self.logger.info("事件监听器设置完成")
    
    def _on_config_changed(self, new_config: SystemConfig) -> None:
        """配置变化处理器
        
        Args:
            new_config: 新的配置对象
        """
        self.logger.info("配置已更新")
        
        # 更新服务容器中的配置对象
        self.service_container.register_instance("config", new_config)
        
        # 发布配置变化事件
        event = Event(
            type="config.changed",
            data={"config": new_config},
            source="architecture_manager"
        )
        self.event_bus.publish(event)
    
    def _on_system_startup(self, event: Event) -> None:
        """系统启动事件处理器
        
        Args:
            event: 启动事件
        """
        self.logger.info("系统启动事件已接收")
        
        # 可以在这里执行系统启动时的初始化逻辑
        # 例如：预热缓存、初始化数据库连接等
    
    def _on_system_shutdown(self, event: Event) -> None:
        """系统关闭事件处理器
        
        Args:
            event: 关闭事件
        """
        self.logger.info("系统关闭事件已接收")
        
        # 可以在这里执行系统关闭时的清理逻辑
        # 例如：保存配置、关闭数据库连接等
        try:
            self.config_manager.save_config()
        except Exception as e:
            self.logger.error(f"保存配置失败: {e}")
    
    def get_service_container(self) -> ServiceContainer:
        """获取服务容器
        
        Returns:
            ServiceContainer: 服务容器实例
        """
        return self.service_container
    
    def get_event_bus(self) -> EventBus:
        """获取事件总线
        
        Returns:
            EventBus: 事件总线实例
        """
        return self.event_bus
    
    def get_config_manager(self) -> EnhancedConfigManager:
        """获取配置管理器
        
        Returns:
            EnhancedConfigManager: 配置管理器实例
        """
        return self.config_manager
    
    def startup(self) -> None:
        """启动架构管理器"""
        self.logger.info("启动架构管理器")
        
        # 发布系统启动事件
        startup_event = Event(
            type="system.startup",
            data={"timestamp": "startup"},
            source="architecture_manager"
        )
        self.event_bus.publish(startup_event)
    
    def shutdown(self) -> None:
        """关闭架构管理器"""
        self.logger.info("关闭架构管理器")
        
        # 发布系统关闭事件
        shutdown_event = Event(
            type="system.shutdown",
            data={"timestamp": "shutdown"},
            source="architecture_manager"
        )
        self.event_bus.publish(shutdown_event)


# 全局架构管理器实例
_global_architecture_manager: Optional[ArchitectureManager] = None


def get_global_architecture_manager(config_path: str = "config.yaml") -> ArchitectureManager:
    """获取全局架构管理器实例
    
    Args:
        config_path: 配置文件路径
        
    Returns:
        ArchitectureManager: 全局架构管理器
    """
    global _global_architecture_manager
    if _global_architecture_manager is None:
        _global_architecture_manager = ArchitectureManager(config_path)
    return _global_architecture_manager


def set_global_architecture_manager(manager: ArchitectureManager) -> None:
    """设置全局架构管理器实例
    
    Args:
        manager: 架构管理器实例
    """
    global _global_architecture_manager
    _global_architecture_manager = manager