"""
行为配置管理器模块

负责管理行为状态配置，支持从YAML配置文件加载行为状态定义，
实现行为状态的增删改查，以及颜色自动分配逻辑。

该管理器使行为状态配置更加灵活，支持动态扩展新的行为类型。
"""

import logging
import yaml
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtGui import QColor


@dataclass
class BehaviorStateConfig:
    """行为状态配置数据类
    
    定义单个行为状态的完整配置信息，包括显示名称、颜色、图标等。
    
    Attributes:
        id: 状态ID（整数，对应检测模型输出）
        name: 状态名称（英文标识，如 "FOCUSED"）
        display_name: 显示名称（中文，如 "专注"）
        color: 颜色（十六进制字符串，如 "#4caf50"）
        rgb_color: RGB颜色元组（用于视频渲染）
        icon: 图标（emoji或图标名称）
        priority: 优先级（用于排序，数值越小优先级越高）
        enabled: 是否启用
        alert_threshold: 告警阈值（可选，用于课堂整体告警）
    """
    id: int
    name: str
    display_name: str
    color: str
    rgb_color: Tuple[int, int, int] = field(default=(255, 255, 255))
    icon: str = "●"
    priority: int = 999
    enabled: bool = True
    alert_threshold: Optional[float] = None
    
    def __post_init__(self):
        """初始化后处理，自动从十六进制颜色转换为RGB"""
        if self.color and not self.rgb_color or self.rgb_color == (255, 255, 255):
            self.rgb_color = self._hex_to_rgb(self.color)
    
    @staticmethod
    def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
        """将十六进制颜色转换为RGB元组
        
        Args:
            hex_color: 十六进制颜色字符串（如 "#4caf50" 或 "4caf50"）
            
        Returns:
            RGB颜色元组 (R, G, B)
        """
        hex_color = hex_color.lstrip('#')
        try:
            return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        except (ValueError, IndexError):
            return (255, 255, 255)  # 默认白色
    
    @staticmethod
    def _rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
        """将RGB元组转换为十六进制颜色
        
        Args:
            rgb: RGB颜色元组 (R, G, B)
            
        Returns:
            十六进制颜色字符串（如 "#4caf50"）
        """
        return '#{:02x}{:02x}{:02x}'.format(*rgb)


class BehaviorConfigManager(QObject):
    """行为配置管理器 - 管理行为状态配置
    
    该管理器负责：
    1. 从YAML配置文件加载行为状态定义
    2. 提供行为状态的增删改查接口
    3. 自动为新状态分配颜色
    4. 确保配置的一致性和有效性
    
    Signals:
        config_changed: 配置改变时发出
        state_added: 添加新状态时发出，参数为状态名称
        state_updated: 更新状态时发出，参数为状态名称
        state_removed: 移除状态时发出，参数为状态名称
    """
    
    # 信号定义
    config_changed = pyqtSignal()
    state_added = pyqtSignal(str)
    state_updated = pyqtSignal(str)
    state_removed = pyqtSignal(str)
    
    # 预定义的颜色池（用于自动分配）
    DEFAULT_COLOR_POOL = [
        "#4caf50",  # 绿色
        "#ff9800",  # 橙色
        "#ffeb3b",  # 黄色
        "#00bcd4",  # 青色
        "#f44336",  # 红色
        "#9c27b0",  # 紫色
        "#2196f3",  # 蓝色
        "#e91e63",  # 粉色
        "#009688",  # 青绿色
        "#ff5722",  # 深橙色
        "#795548",  # 棕色
        "#607d8b",  # 蓝灰色
    ]
    
    def __init__(self):
        """初始化行为配置管理器"""
        super().__init__()
        self.logger = logging.getLogger('BehaviorConfigManager')
        self._states: Dict[str, BehaviorStateConfig] = {}
        self._states_by_id: Dict[int, BehaviorStateConfig] = {}
        self.logger.info("行为配置管理器初始化完成")
    
    def load_config(self, config_data: dict) -> bool:
        """从配置字典加载行为状态配置
        
        Args:
            config_data: 配置字典，应包含 'behavior_states' 键
            
        Returns:
            bool: 加载成功返回True，失败返回False
        """
        try:
            if 'behavior_states' not in config_data:
                self.logger.error("配置数据中缺少 'behavior_states' 键")
                return False
            
            behavior_states = config_data['behavior_states']
            if not isinstance(behavior_states, list):
                self.logger.error("'behavior_states' 应该是一个列表")
                return False
            
            # 清空现有配置
            self._states.clear()
            self._states_by_id.clear()
            
            # 加载每个行为状态
            for state_data in behavior_states:
                state_config = self._parse_state_config(state_data)
                if state_config:
                    self._add_state_internal(state_config)
            
            self.logger.info(f"成功加载 {len(self._states)} 个行为状态配置")
            self.config_changed.emit()
            return True
            
        except Exception as e:
            self.logger.error(f"加载配置失败: {str(e)}", exc_info=True)
            return False
    
    def load_from_file(self, config_file: str) -> bool:
        """从YAML配置文件加载行为状态配置
        
        Args:
            config_file: YAML配置文件路径
            
        Returns:
            bool: 加载成功返回True，失败返回False
        """
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config_data = yaml.safe_load(f)
            
            return self.load_config(config_data)
            
        except FileNotFoundError:
            self.logger.error(f"配置文件不存在: {config_file}")
            return False
        except yaml.YAMLError as e:
            self.logger.error(f"YAML解析错误: {str(e)}")
            return False
        except Exception as e:
            self.logger.error(f"加载配置文件失败: {str(e)}", exc_info=True)
            return False
    
    def _parse_state_config(self, state_data: dict) -> Optional[BehaviorStateConfig]:
        """解析单个行为状态配置
        
        Args:
            state_data: 状态配置字典
            
        Returns:
            Optional[BehaviorStateConfig]: 解析成功返回配置对象，失败返回None
        """
        try:
            # 必需字段
            state_id = state_data.get('id')
            name = state_data.get('label') or state_data.get('name')
            display_name = state_data.get('name') or state_data.get('display_name')
            
            if state_id is None or not name or not display_name:
                self.logger.warning(f"状态配置缺少必需字段: {state_data}")
                return None
            
            # 颜色处理
            color_value = state_data.get('color')
            if isinstance(color_value, list) and len(color_value) == 3:
                # RGB列表格式 [R, G, B]
                rgb_color = tuple(color_value)
                color = BehaviorStateConfig._rgb_to_hex(rgb_color)
            elif isinstance(color_value, str):
                # 十六进制字符串格式
                color = color_value
                rgb_color = BehaviorStateConfig._hex_to_rgb(color)
            else:
                # 使用自动分配的颜色
                color = self._allocate_color()
                rgb_color = BehaviorStateConfig._hex_to_rgb(color)
            
            # 可选字段
            icon = state_data.get('icon', '●')
            priority = state_data.get('priority', state_id)
            enabled = state_data.get('enabled', True)
            alert_threshold = state_data.get('alert_threshold')
            
            return BehaviorStateConfig(
                id=state_id,
                name=name,
                display_name=display_name,
                color=color,
                rgb_color=rgb_color,
                icon=icon,
                priority=priority,
                enabled=enabled,
                alert_threshold=alert_threshold
            )
            
        except Exception as e:
            self.logger.error(f"解析状态配置失败: {str(e)}", exc_info=True)
            return None
    
    def _add_state_internal(self, state: BehaviorStateConfig) -> None:
        """内部方法：添加状态到管理器（不发送信号）
        
        Args:
            state: 行为状态配置对象
        """
        self._states[state.name] = state
        self._states_by_id[state.id] = state
        self.logger.debug(f"添加行为状态: {state.name} (ID: {state.id})")
    
    def get_behavior_states(self) -> List[BehaviorStateConfig]:
        """获取所有行为状态配置列表
        
        Returns:
            List[BehaviorStateConfig]: 按优先级排序的行为状态列表
        """
        states = list(self._states.values())
        states.sort(key=lambda s: s.priority)
        return states
    
    def get_enabled_states(self) -> List[BehaviorStateConfig]:
        """获取所有已启用的行为状态配置列表
        
        Returns:
            List[BehaviorStateConfig]: 按优先级排序的已启用行为状态列表
        """
        states = [s for s in self._states.values() if s.enabled]
        states.sort(key=lambda s: s.priority)
        return states
    
    def get_state_by_name(self, name: str) -> Optional[BehaviorStateConfig]:
        """根据名称获取行为状态配置
        
        Args:
            name: 状态名称（英文标识）
            
        Returns:
            Optional[BehaviorStateConfig]: 状态配置对象，不存在则返回None
        """
        return self._states.get(name)
    
    def get_state_by_id(self, state_id: int) -> Optional[BehaviorStateConfig]:
        """根据ID获取行为状态配置
        
        Args:
            state_id: 状态ID
            
        Returns:
            Optional[BehaviorStateConfig]: 状态配置对象，不存在则返回None
        """
        return self._states_by_id.get(state_id)
    
    def add_behavior_state(self, state: BehaviorStateConfig) -> bool:
        """添加新的行为状态
        
        Args:
            state: 行为状态配置对象
            
        Returns:
            bool: 添加成功返回True，失败返回False
        """
        try:
            # 检查是否已存在
            if state.name in self._states:
                self.logger.warning(f"行为状态已存在: {state.name}")
                return False
            
            if state.id in self._states_by_id:
                self.logger.warning(f"行为状态ID已存在: {state.id}")
                return False
            
            # 如果没有指定颜色，自动分配
            if not state.color or state.color == '#ffffff':
                state.color = self._allocate_color()
                state.rgb_color = BehaviorStateConfig._hex_to_rgb(state.color)
            
            # 添加状态
            self._add_state_internal(state)
            
            # 发送信号
            self.state_added.emit(state.name)
            self.config_changed.emit()
            
            self.logger.info(f"成功添加行为状态: {state.name}")
            return True
            
        except Exception as e:
            self.logger.error(f"添加行为状态失败: {str(e)}", exc_info=True)
            return False
    
    def update_behavior_state(self, name: str, state: BehaviorStateConfig) -> bool:
        """更新行为状态配置
        
        Args:
            name: 要更新的状态名称
            state: 新的状态配置对象
            
        Returns:
            bool: 更新成功返回True，失败返回False
        """
        try:
            if name not in self._states:
                self.logger.warning(f"行为状态不存在: {name}")
                return False
            
            old_state = self._states[name]
            
            # 如果ID改变，需要更新ID索引
            if old_state.id != state.id:
                if state.id in self._states_by_id:
                    self.logger.warning(f"新的状态ID已被使用: {state.id}")
                    return False
                del self._states_by_id[old_state.id]
            
            # 更新状态
            self._states[name] = state
            self._states_by_id[state.id] = state
            
            # 发送信号
            self.state_updated.emit(name)
            self.config_changed.emit()
            
            self.logger.info(f"成功更新行为状态: {name}")
            return True
            
        except Exception as e:
            self.logger.error(f"更新行为状态失败: {str(e)}", exc_info=True)
            return False
    
    def remove_behavior_state(self, name: str) -> bool:
        """移除行为状态
        
        Args:
            name: 要移除的状态名称
            
        Returns:
            bool: 移除成功返回True，失败返回False
        """
        try:
            if name not in self._states:
                self.logger.warning(f"行为状态不存在: {name}")
                return False
            
            state = self._states[name]
            
            # 移除状态
            del self._states[name]
            del self._states_by_id[state.id]
            
            # 发送信号
            self.state_removed.emit(name)
            self.config_changed.emit()
            
            self.logger.info(f"成功移除行为状态: {name}")
            return True
            
        except Exception as e:
            self.logger.error(f"移除行为状态失败: {str(e)}", exc_info=True)
            return False
    
    def _allocate_color(self) -> str:
        """自动分配颜色给新状态
        
        从预定义的颜色池中选择一个未被使用的颜色。
        如果所有颜色都已使用，则生成一个随机颜色。
        
        Returns:
            str: 十六进制颜色字符串
        """
        # 获取已使用的颜色
        used_colors = {state.color for state in self._states.values()}
        
        # 从颜色池中选择未使用的颜色
        for color in self.DEFAULT_COLOR_POOL:
            if color not in used_colors:
                return color
        
        # 如果颜色池用完，生成随机颜色
        import random
        r = random.randint(50, 255)
        g = random.randint(50, 255)
        b = random.randint(50, 255)
        return BehaviorStateConfig._rgb_to_hex((r, g, b))
    
    def get_color_for_state(self, name: str) -> Optional[str]:
        """获取指定状态的颜色
        
        Args:
            name: 状态名称
            
        Returns:
            Optional[str]: 十六进制颜色字符串，状态不存在则返回None
        """
        state = self.get_state_by_name(name)
        return state.color if state else None
    
    def get_rgb_color_for_state(self, name: str) -> Optional[Tuple[int, int, int]]:
        """获取指定状态的RGB颜色
        
        Args:
            name: 状态名称
            
        Returns:
            Optional[Tuple[int, int, int]]: RGB颜色元组，状态不存在则返回None
        """
        state = self.get_state_by_name(name)
        return state.rgb_color if state else None
    
    def get_display_name(self, name: str) -> str:
        """获取指定状态的显示名称
        
        Args:
            name: 状态名称（英文标识）
            
        Returns:
            str: 显示名称（中文），状态不存在则返回原名称
        """
        state = self.get_state_by_name(name)
        return state.display_name if state else name
    
    def get_state_count(self) -> int:
        """获取行为状态总数
        
        Returns:
            int: 行为状态总数
        """
        return len(self._states)
    
    def get_enabled_state_count(self) -> int:
        """获取已启用的行为状态数量
        
        Returns:
            int: 已启用的行为状态数量
        """
        return sum(1 for state in self._states.values() if state.enabled)
    
    def validate_config(self) -> Tuple[bool, List[str]]:
        """验证配置的有效性
        
        检查配置是否存在问题，如：
        - ID冲突
        - 颜色冲突
        - 缺少必需字段
        
        Returns:
            Tuple[bool, List[str]]: (是否有效, 错误消息列表)
        """
        errors = []
        
        # 检查ID唯一性
        id_counts = {}
        for state in self._states.values():
            id_counts[state.id] = id_counts.get(state.id, 0) + 1
        
        for state_id, count in id_counts.items():
            if count > 1:
                errors.append(f"状态ID {state_id} 被多个状态使用")
        
        # 检查颜色冲突（警告，不是错误）
        color_counts = {}
        for state in self._states.values():
            color_counts[state.color] = color_counts.get(state.color, 0) + 1
        
        for color, count in color_counts.items():
            if count > 1:
                self.logger.warning(f"颜色 {color} 被多个状态使用")
        
        # 检查必需字段
        for state in self._states.values():
            if not state.name:
                errors.append(f"状态ID {state.id} 缺少名称")
            if not state.display_name:
                errors.append(f"状态 {state.name} 缺少显示名称")
        
        is_valid = len(errors) == 0
        return is_valid, errors
