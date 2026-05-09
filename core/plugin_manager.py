"""
插件管理器模块

提供插件的动态加载、卸载、版本管理和热切换功能。
支持检测模型的插件化架构。
"""

import os
import sys
import importlib
import importlib.util
import inspect
import threading
import json
import time
import hashlib
from typing import Dict, Any, Optional, List, Type, Protocol, Callable
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
import logging
from packaging import version
from enum import Enum

logger = logging.getLogger(__name__)


@dataclass
class PluginInfo:
    """插件信息"""
    name: str
    version: str
    description: str = ""
    author: str = ""
    dependencies: List[str] = field(default_factory=list)
    min_system_version: str = "1.0.0"
    plugin_type: str = "detector"
    entry_point: str = ""
    config_schema: Dict[str, Any] = field(default_factory=dict)
    api_version: str = "1.0.0"  # 插件API版本
    compatibility: List[str] = field(default_factory=list)  # 兼容的系统版本列表


class PluginState(Enum):
    """插件状态"""
    UNLOADED = "unloaded"
    LOADING = "loading"
    LOADED = "loaded"
    ACTIVE = "active"
    ERROR = "error"
    SWITCHING = "switching"


class HotSwitchMode(Enum):
    """热切换模式"""
    IMMEDIATE = "immediate"  # 立即切换
    GRACEFUL = "graceful"    # 优雅切换（等待当前任务完成）
    QUEUED = "queued"        # 队列切换（在下一个处理周期切换）


class DetectorPlugin(Protocol):
    """检测器插件接口协议"""
    
    def get_info(self) -> PluginInfo:
        """获取插件信息"""
        ...
    
    def initialize(self, config: Dict[str, Any]) -> None:
        """初始化插件"""
        ...
    
    def detect(self, frame) -> List[Any]:
        """执行检测"""
        ...
    
    def detect_batch(self, frames: List[Any]) -> List[List[Any]]:
        """批量检测"""
        ...
    
    def cleanup(self) -> None:
        """清理资源"""
        ...


class PluginError(Exception):
    """插件相关错误基类"""
    pass


class PluginLoadError(PluginError):
    """插件加载错误"""
    pass


class PluginVersionError(PluginError):
    """插件版本错误"""
    pass


class PluginInterfaceError(PluginError):
    """插件接口错误"""
    pass


@dataclass
class LoadedPlugin:
    """已加载的插件"""
    info: PluginInfo
    instance: DetectorPlugin
    module: Any
    config: Dict[str, Any] = field(default_factory=dict)
    is_active: bool = False
    state: PluginState = PluginState.LOADED
    load_time: float = field(default_factory=time.time)
    last_used: float = field(default_factory=time.time)
    usage_count: int = 0
    error_count: int = 0
    checksum: str = ""  # 插件文件校验和


@dataclass
class VersionCompatibility:
    """版本兼容性信息"""
    plugin_version: str
    system_version: str
    api_version: str
    is_compatible: bool
    compatibility_score: float  # 0.0-1.0，兼容性评分
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


class PluginManager:
    """插件管理器
    
    提供插件的动态加载、卸载、版本管理和热切换功能。
    """
    
    def __init__(self, plugin_dir: str = "plugins", system_version: str = "1.0.0", api_version: str = "1.0.0"):
        """
        初始化插件管理器
        
        Args:
            plugin_dir: 插件目录路径
            system_version: 系统版本
            api_version: 插件API版本
        """
        self.plugin_dir = Path(plugin_dir)
        self.system_version = system_version
        self.api_version = api_version
        
        # 已加载的插件
        self._loaded_plugins: Dict[str, LoadedPlugin] = {}
        
        # 当前活动插件
        self._active_plugin: Optional[str] = None
        
        # 线程锁
        self._lock = threading.RLock()
        
        # 插件搜索路径
        self._search_paths: List[Path] = [self.plugin_dir]
        
        # 热切换相关
        self._switch_callbacks: List[Callable[[str, str], None]] = []  # (old_plugin, new_plugin)
        self._switch_mode = HotSwitchMode.GRACEFUL
        self._switching_lock = threading.Lock()
        
        # 版本兼容性缓存
        self._compatibility_cache: Dict[str, VersionCompatibility] = {}
        
        # 插件监控
        self._plugin_monitor_enabled = True
        self._monitor_thread: Optional[threading.Thread] = None
        
        # 创建插件目录
        self.plugin_dir.mkdir(parents=True, exist_ok=True)
        
        # 启动插件监控
        self._start_plugin_monitor()
        
        logger.info(f"插件管理器初始化完成，插件目录: {self.plugin_dir}")
    
    def set_hot_switch_mode(self, mode: HotSwitchMode) -> None:
        """设置热切换模式"""
        self._switch_mode = mode
        logger.info(f"热切换模式设置为: {mode.value}")
    
    def add_switch_callback(self, callback: Callable[[str, str], None]) -> None:
        """添加插件切换回调"""
        self._switch_callbacks.append(callback)
    
    def check_version_compatibility(self, plugin_info: PluginInfo) -> VersionCompatibility:
        """检查版本兼容性"""
        cache_key = f"{plugin_info.name}_{plugin_info.version}_{self.system_version}_{self.api_version}"
        
        if cache_key in self._compatibility_cache:
            return self._compatibility_cache[cache_key]
        
        compatibility = self._analyze_compatibility(plugin_info)
        self._compatibility_cache[cache_key] = compatibility
        
        return compatibility
    
    def _analyze_compatibility(self, plugin_info: PluginInfo) -> VersionCompatibility:
        """分析版本兼容性"""
        warnings = []
        errors = []
        compatibility_score = 1.0
        
        try:
            # 检查最低系统版本要求
            if version.parse(plugin_info.min_system_version) > version.parse(self.system_version):
                errors.append(f"插件需要系统版本 >= {plugin_info.min_system_version}, 当前版本: {self.system_version}")
                compatibility_score = 0.0
            
            # 检查API版本兼容性
            plugin_api_version = plugin_info.api_version
            if version.parse(plugin_api_version) > version.parse(self.api_version):
                errors.append(f"插件需要API版本 >= {plugin_api_version}, 当前版本: {self.api_version}")
                compatibility_score = 0.0
            elif version.parse(plugin_api_version) < version.parse(self.api_version):
                # API版本较低，可能兼容但需要警告
                major_diff = version.parse(self.api_version).major - version.parse(plugin_api_version).major
                if major_diff > 0:
                    warnings.append(f"插件API版本较旧 ({plugin_api_version})，可能存在兼容性问题")
                    compatibility_score *= 0.8
            
            # 检查兼容性列表
            if plugin_info.compatibility:
                system_compatible = False
                for compat_version in plugin_info.compatibility:
                    if version.parse(compat_version) == version.parse(self.system_version):
                        system_compatible = True
                        break
                
                if not system_compatible:
                    warnings.append(f"系统版本 {self.system_version} 不在插件兼容性列表中")
                    compatibility_score *= 0.9
            
            is_compatible = len(errors) == 0
            
        except Exception as e:
            errors.append(f"版本兼容性检查失败: {e}")
            is_compatible = False
            compatibility_score = 0.0
        
        return VersionCompatibility(
            plugin_version=plugin_info.version,
            system_version=self.system_version,
            api_version=self.api_version,
            is_compatible=is_compatible,
            compatibility_score=compatibility_score,
            warnings=warnings,
            errors=errors
        )
    
    def get_plugin_checksum(self, plugin_path: Path) -> str:
        """计算插件文件校验和"""
        try:
            plugin_files = []
            
            # 收集所有Python文件
            for py_file in plugin_path.glob("*.py"):
                with open(py_file, 'rb') as f:
                    plugin_files.append(f.read())
            
            # 包含配置文件
            config_file = plugin_path / "plugin.json"
            if config_file.exists():
                with open(config_file, 'rb') as f:
                    plugin_files.append(f.read())
            
            # 计算整体校验和
            combined_content = b''.join(plugin_files)
            return hashlib.md5(combined_content).hexdigest()
            
        except Exception as e:
            logger.warning(f"计算插件校验和失败: {e}")
            return ""
    
    def detect_plugin_changes(self, plugin_name: str) -> bool:
        """检测插件是否有变化"""
        if plugin_name not in self._loaded_plugins:
            return False
        
        loaded_plugin = self._loaded_plugins[plugin_name]
        plugin_path = self._find_plugin_path(plugin_name)
        
        if not plugin_path:
            return True  # 插件文件不存在，视为有变化
        
        current_checksum = self.get_plugin_checksum(plugin_path)
        return current_checksum != loaded_plugin.checksum
    
    def hot_switch_plugin(self, new_plugin_name: str, config: Optional[Dict[str, Any]] = None) -> bool:
        """
        热切换插件
        
        Args:
            new_plugin_name: 新插件名称
            config: 新插件配置
            
        Returns:
            是否切换成功
        """
        with self._switching_lock:
            try:
                old_plugin_name = self._active_plugin
                
                # 设置切换状态
                if old_plugin_name and old_plugin_name in self._loaded_plugins:
                    self._loaded_plugins[old_plugin_name].state = PluginState.SWITCHING
                
                # 根据切换模式执行不同的策略
                if self._switch_mode == HotSwitchMode.IMMEDIATE:
                    success = self._immediate_switch(new_plugin_name, config)
                elif self._switch_mode == HotSwitchMode.GRACEFUL:
                    success = self._graceful_switch(new_plugin_name, config)
                else:  # QUEUED
                    success = self._queued_switch(new_plugin_name, config)
                
                if success:
                    # 触发切换回调
                    for callback in self._switch_callbacks:
                        try:
                            callback(old_plugin_name, new_plugin_name)
                        except Exception as e:
                            logger.warning(f"插件切换回调失败: {e}")
                    
                    logger.info(f"热切换插件成功: {old_plugin_name} -> {new_plugin_name}")
                else:
                    # 恢复状态
                    if old_plugin_name and old_plugin_name in self._loaded_plugins:
                        self._loaded_plugins[old_plugin_name].state = PluginState.ACTIVE
                
                return success
                
            except Exception as e:
                logger.error(f"热切换插件失败: {e}")
                return False
    
    def _immediate_switch(self, new_plugin_name: str, config: Optional[Dict[str, Any]]) -> bool:
        """立即切换插件"""
        try:
            # 如果新插件未加载，先加载
            if new_plugin_name not in self._loaded_plugins:
                if not self.load_plugin(new_plugin_name, config):
                    return False
            
            # 直接切换
            return self.set_active_plugin(new_plugin_name)
            
        except Exception as e:
            logger.error(f"立即切换失败: {e}")
            return False
    
    def _graceful_switch(self, new_plugin_name: str, config: Optional[Dict[str, Any]]) -> bool:
        """优雅切换插件（等待当前任务完成）"""
        try:
            # 预加载新插件
            if new_plugin_name not in self._loaded_plugins:
                if not self.load_plugin(new_plugin_name, config):
                    return False
            
            # 等待当前插件空闲（简化实现，实际应该检查插件是否在处理任务）
            time.sleep(0.1)
            
            # 切换插件
            return self.set_active_plugin(new_plugin_name)
            
        except Exception as e:
            logger.error(f"优雅切换失败: {e}")
            return False
    
    def _queued_switch(self, new_plugin_name: str, config: Optional[Dict[str, Any]]) -> bool:
        """队列切换插件（在下一个处理周期切换）"""
        try:
            # 预加载新插件
            if new_plugin_name not in self._loaded_plugins:
                if not self.load_plugin(new_plugin_name, config):
                    return False
            
            # 标记为待切换（实际应用中可以使用队列）
            # 这里简化为延迟切换
            def delayed_switch():
                time.sleep(0.5)  # 模拟等待下一个处理周期
                self.set_active_plugin(new_plugin_name)
            
            threading.Thread(target=delayed_switch, daemon=True).start()
            return True
            
        except Exception as e:
            logger.error(f"队列切换失败: {e}")
            return False
    
    def auto_reload_changed_plugins(self) -> List[str]:
        """自动重新加载有变化的插件"""
        reloaded_plugins = []
        
        with self._lock:
            for plugin_name in list(self._loaded_plugins.keys()):
                if self.detect_plugin_changes(plugin_name):
                    logger.info(f"检测到插件 {plugin_name} 有变化，自动重新加载")
                    
                    # 保存当前配置
                    current_config = self._loaded_plugins[plugin_name].config
                    was_active = self._active_plugin == plugin_name
                    
                    # 重新加载
                    if self.reload_plugin(plugin_name, current_config):
                        reloaded_plugins.append(plugin_name)
                        
                        # 如果之前是活动插件，重新激活
                        if was_active:
                            self.set_active_plugin(plugin_name)
        
        return reloaded_plugins
    
    def get_plugin_statistics(self) -> Dict[str, Any]:
        """获取插件统计信息"""
        with self._lock:
            stats = {
                'total_plugins': len(self._loaded_plugins),
                'active_plugin': self._active_plugin,
                'plugins': {}
            }
            
            for name, plugin in self._loaded_plugins.items():
                stats['plugins'][name] = {
                    'version': plugin.info.version,
                    'state': plugin.state.value,
                    'load_time': plugin.load_time,
                    'last_used': plugin.last_used,
                    'usage_count': plugin.usage_count,
                    'error_count': plugin.error_count,
                    'is_active': plugin.is_active
                }
            
            return stats
    
    def _start_plugin_monitor(self) -> None:
        """启动插件监控线程"""
        if not self._plugin_monitor_enabled:
            return
        
        def monitor_loop():
            while self._plugin_monitor_enabled:
                try:
                    # 检查插件变化
                    self.auto_reload_changed_plugins()
                    
                    # 更新插件使用统计
                    self._update_plugin_stats()
                    
                    time.sleep(5)  # 每5秒检查一次
                    
                except Exception as e:
                    logger.error(f"插件监控失败: {e}")
                    time.sleep(10)  # 出错时延长检查间隔
        
        self._monitor_thread = threading.Thread(target=monitor_loop, daemon=True)
        self._monitor_thread.start()
        logger.info("插件监控线程已启动")
    
    def _update_plugin_stats(self) -> None:
        """更新插件统计信息"""
        current_time = time.time()
        
        with self._lock:
            for plugin in self._loaded_plugins.values():
                if plugin.is_active:
                    plugin.last_used = current_time
    
    def stop_plugin_monitor(self) -> None:
        """停止插件监控"""
        self._plugin_monitor_enabled = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=1.0)
        logger.info("插件监控已停止")
    
    def add_search_path(self, path: str) -> None:
        """添加插件搜索路径"""
        search_path = Path(path)
        if search_path not in self._search_paths:
            self._search_paths.append(search_path)
            logger.info(f"添加插件搜索路径: {search_path}")
    
    def discover_plugins(self) -> List[PluginInfo]:
        """发现可用的插件"""
        discovered = []
        
        for search_path in self._search_paths:
            if not search_path.exists():
                continue
                
            for plugin_path in search_path.iterdir():
                if plugin_path.is_dir():
                    info = self._load_plugin_info(plugin_path)
                    if info:
                        discovered.append(info)
        
        logger.info(f"发现 {len(discovered)} 个插件")
        return discovered
    
    def load_plugin(self, plugin_name: str, config: Optional[Dict[str, Any]] = None) -> bool:
        """
        加载插件
        
        Args:
            plugin_name: 插件名称
            config: 插件配置
            
        Returns:
            是否加载成功
        """
        with self._lock:
            if plugin_name in self._loaded_plugins:
                logger.warning(f"插件 {plugin_name} 已经加载")
                return True
            
            try:
                # 查找插件
                plugin_path = self._find_plugin_path(plugin_name)
                if not plugin_path:
                    raise PluginLoadError(f"未找到插件: {plugin_name}")
                
                # 加载插件信息
                plugin_info = self._load_plugin_info(plugin_path)
                if not plugin_info:
                    raise PluginLoadError(f"无法加载插件信息: {plugin_name}")
                
                # 版本兼容性检查
                compatibility = self.check_version_compatibility(plugin_info)
                if not compatibility.is_compatible:
                    raise PluginVersionError(f"版本不兼容: {', '.join(compatibility.errors)}")
                
                # 记录兼容性警告
                for warning in compatibility.warnings:
                    logger.warning(f"插件 {plugin_name}: {warning}")
                
                # 加载插件模块
                module = self._load_plugin_module(plugin_path, plugin_info)
                
                # 创建插件实例
                instance = self._create_plugin_instance(module, plugin_info)
                
                # 验证插件接口
                self._validate_plugin_interface(instance)
                
                # 初始化插件
                plugin_config = config or {}
                instance.initialize(plugin_config)
                
                # 计算插件校验和
                plugin_checksum = self.get_plugin_checksum(plugin_path)
                
                # 保存已加载的插件
                loaded_plugin = LoadedPlugin(
                    info=plugin_info,
                    instance=instance,
                    module=module,
                    config=plugin_config,
                    state=PluginState.LOADED,
                    checksum=plugin_checksum
                )
                self._loaded_plugins[plugin_name] = loaded_plugin
                
                logger.info(f"插件 {plugin_name} 加载成功")
                return True
                
            except Exception as e:
                logger.error(f"加载插件 {plugin_name} 失败: {e}")
                raise PluginLoadError(f"加载插件失败: {e}")
    
    def unload_plugin(self, plugin_name: str) -> bool:
        """
        卸载插件
        
        Args:
            plugin_name: 插件名称
            
        Returns:
            是否卸载成功
        """
        with self._lock:
            if plugin_name not in self._loaded_plugins:
                logger.warning(f"插件 {plugin_name} 未加载")
                return True
            
            try:
                loaded_plugin = self._loaded_plugins[plugin_name]
                
                # 如果是当前活动插件，先切换到其他插件
                if self._active_plugin == plugin_name:
                    self._active_plugin = None
                
                # 清理插件资源
                try:
                    loaded_plugin.instance.cleanup()
                except Exception as e:
                    logger.warning(f"插件 {plugin_name} 清理失败: {e}")
                
                # 从已加载插件中移除
                del self._loaded_plugins[plugin_name]
                
                # 从模块缓存中移除
                module_name = f"plugin_{plugin_name}"
                if module_name in sys.modules:
                    del sys.modules[module_name]
                
                logger.info(f"插件 {plugin_name} 卸载成功")
                return True
                
            except Exception as e:
                logger.error(f"卸载插件 {plugin_name} 失败: {e}")
                return False
    
    def get_loaded_plugins(self) -> List[str]:
        """获取已加载的插件列表"""
        with self._lock:
            return list(self._loaded_plugins.keys())
    
    def get_plugin_info(self, plugin_name: str) -> Optional[PluginInfo]:
        """获取插件信息"""
        with self._lock:
            loaded_plugin = self._loaded_plugins.get(plugin_name)
            return loaded_plugin.info if loaded_plugin else None
    
    def set_active_plugin(self, plugin_name: str) -> bool:
        """
        设置活动插件
        
        Args:
            plugin_name: 插件名称
            
        Returns:
            是否设置成功
        """
        with self._lock:
            if plugin_name not in self._loaded_plugins:
                logger.error(f"插件 {plugin_name} 未加载")
                return False
            
            # 停用当前活动插件
            if self._active_plugin:
                old_plugin = self._loaded_plugins[self._active_plugin]
                old_plugin.is_active = False
                old_plugin.state = PluginState.LOADED
            
            # 激活新插件
            new_plugin = self._loaded_plugins[plugin_name]
            new_plugin.is_active = True
            new_plugin.state = PluginState.ACTIVE
            new_plugin.usage_count += 1
            self._active_plugin = plugin_name
            
            logger.info(f"切换到插件: {plugin_name}")
            return True
    
    def get_active_plugin(self) -> Optional[DetectorPlugin]:
        """获取当前活动插件实例"""
        with self._lock:
            if not self._active_plugin:
                return None
            
            loaded_plugin = self._loaded_plugins.get(self._active_plugin)
            return loaded_plugin.instance if loaded_plugin else None
    
    def get_active_plugin_name(self) -> Optional[str]:
        """获取当前活动插件名称"""
        with self._lock:
            return self._active_plugin
    
    def hot_switch_plugin(self, new_plugin_name: str, config: Optional[Dict[str, Any]] = None) -> bool:
        """
        热切换插件
        
        Args:
            new_plugin_name: 新插件名称
            config: 新插件配置
            
        Returns:
            是否切换成功
        """
        with self._switching_lock:
            try:
                old_plugin_name = self._active_plugin
                
                # 设置切换状态
                if old_plugin_name and old_plugin_name in self._loaded_plugins:
                    self._loaded_plugins[old_plugin_name].state = PluginState.SWITCHING
                
                # 根据切换模式执行不同的策略
                if self._switch_mode == HotSwitchMode.IMMEDIATE:
                    success = self._immediate_switch(new_plugin_name, config)
                elif self._switch_mode == HotSwitchMode.GRACEFUL:
                    success = self._graceful_switch(new_plugin_name, config)
                else:  # QUEUED
                    success = self._queued_switch(new_plugin_name, config)
                
                if success:
                    # 触发切换回调
                    for callback in self._switch_callbacks:
                        try:
                            callback(old_plugin_name, new_plugin_name)
                        except Exception as e:
                            logger.warning(f"插件切换回调失败: {e}")
                    
                    logger.info(f"热切换插件成功: {old_plugin_name} -> {new_plugin_name}")
                else:
                    # 恢复状态
                    if old_plugin_name and old_plugin_name in self._loaded_plugins:
                        self._loaded_plugins[old_plugin_name].state = PluginState.ACTIVE
                
                return success
                
            except Exception as e:
                logger.error(f"热切换插件失败: {e}")
                return False
    
    def reload_plugin(self, plugin_name: str, config: Optional[Dict[str, Any]] = None) -> bool:
        """
        重新加载插件
        
        Args:
            plugin_name: 插件名称
            config: 插件配置
            
        Returns:
            是否重新加载成功
        """
        with self._lock:
            was_active = self._active_plugin == plugin_name
            
            # 卸载插件
            if not self.unload_plugin(plugin_name):
                return False
            
            # 重新加载插件
            if not self.load_plugin(plugin_name, config):
                return False
            
            # 如果之前是活动插件，重新激活
            if was_active:
                self.set_active_plugin(plugin_name)
            
            logger.info(f"插件 {plugin_name} 重新加载成功")
            return True
    
    def _find_plugin_path(self, plugin_name: str) -> Optional[Path]:
        """查找插件路径"""
        for search_path in self._search_paths:
            plugin_path = search_path / plugin_name
            if plugin_path.exists() and plugin_path.is_dir():
                return plugin_path
        return None
    
    def _load_plugin_info(self, plugin_path: Path) -> Optional[PluginInfo]:
        """加载插件信息"""
        try:
            info_file = plugin_path / "plugin.json"
            if not info_file.exists():
                return None
            
            with open(info_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            return PluginInfo(**data)
            
        except Exception as e:
            logger.error(f"加载插件信息失败 {plugin_path}: {e}")
            return None
    
    def _check_version_compatibility(self, plugin_info: PluginInfo) -> None:
        """检查版本兼容性（保留向后兼容）"""
        compatibility = self.check_version_compatibility(plugin_info)
        if not compatibility.is_compatible:
            raise PluginVersionError(f"版本不兼容: {', '.join(compatibility.errors)}")
    
    def _load_plugin_module(self, plugin_path: Path, plugin_info: PluginInfo) -> Any:
        """加载插件模块"""
        try:
            # 构建模块路径
            module_file = plugin_path / f"{plugin_info.entry_point}.py"
            if not module_file.exists():
                raise PluginLoadError(f"插件入口文件不存在: {module_file}")
            
            # 动态加载模块
            module_name = f"plugin_{plugin_info.name}"
            spec = importlib.util.spec_from_file_location(module_name, module_file)
            if not spec or not spec.loader:
                raise PluginLoadError(f"无法创建模块规范: {module_file}")
            
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
            
            return module
            
        except Exception as e:
            raise PluginLoadError(f"加载插件模块失败: {e}")
    
    def _create_plugin_instance(self, module: Any, plugin_info: PluginInfo) -> DetectorPlugin:
        """创建插件实例"""
        try:
            # 查找插件类
            plugin_class = None
            
            # 首先尝试查找与插件名称匹配的类
            class_name_candidates = [
                plugin_info.name.replace('_', '').title() + 'Plugin',
                plugin_info.name.title().replace('_', '') + 'Plugin',
                plugin_info.name.upper() + 'Plugin',
                'YOLODetectorPlugin',
                'UltralyticsYOLODetectorPlugin'
            ]
            
            for name, obj in inspect.getmembers(module, inspect.isclass):
                # 检查是否是插件类（有必需的方法且不是基类）
                if (hasattr(obj, 'get_info') and hasattr(obj, 'detect') and 
                    hasattr(obj, '_detect_single') and hasattr(obj, '_load_model') and
                    name != 'BaseDetectorPlugin'):
                    plugin_class = obj
                    break
                
                # 或者检查类名是否匹配
                if name in class_name_candidates:
                    plugin_class = obj
                    break
            
            if not plugin_class:
                raise PluginInterfaceError("未找到有效的插件类")
            
            # 创建实例
            instance = plugin_class()
            return instance
            
        except Exception as e:
            raise PluginLoadError(f"创建插件实例失败: {e}")
    
    def _validate_plugin_interface(self, instance: Any) -> None:
        """验证插件接口"""
        required_methods = ['get_info', 'initialize', 'detect', 'detect_batch', 'cleanup']
        
        for method_name in required_methods:
            if not hasattr(instance, method_name):
                raise PluginInterfaceError(f"插件缺少必需方法: {method_name}")
            
            method = getattr(instance, method_name)
            if not callable(method):
                raise PluginInterfaceError(f"插件方法不可调用: {method_name}")