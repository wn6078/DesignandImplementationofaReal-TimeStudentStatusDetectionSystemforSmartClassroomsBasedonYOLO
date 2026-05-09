# -*- coding: utf-8 -*-
"""
行为状态枚举模块

定义学生行为状态枚举类，包含专注、走神、低头、举手、使用电子设备、睡觉/趴桌六种状态。
设计为可扩展，方便以后增加新的检测状态。
"""

from enum import IntEnum
from typing import Dict, List, Tuple, Optional


class BehaviorState(IntEnum):
    """
    学生行为状态枚举
    
    包含八种基本行为状态：
    - HAND_UP: 举手
    - READING: 阅读
    - WRITING: 写作
    - USING_DEVICE: 使用电子设备/看手机
    - HEAD_DOWN: 低头
    - SLEEPING: 睡觉/趴桌
    - FOCUSED: 专注/听讲（用于兼容旧配置和测试）
    - DISTRACTED: 走神/东张西望（用于兼容旧配置和测试）
    
    设计为可扩展，新增状态只需添加新的枚举值即可。
    
    注意：这些值必须与YOLO模型的类别顺序一致
    参考: 检测模块/dataset/classroom_behavior.yaml
    标准映射：
    - class 0: 举手 (HAND_UP)
    - class 1: 阅读 (READING)
    - class 2: 写作 (WRITING)
    - class 3: 使用手机 (USING_DEVICE)
    - class 4: 低头 (HEAD_DOWN)
    - class 5: 趴桌 (SLEEPING)
    
    兼容映射（用于旧配置）：
    - class 0: 专注 (FOCUSED)
    - class 1: 走神 (DISTRACTED)
    """
    
    HAND_UP = 0          # 举手
    READING = 1          # 阅读
    WRITING = 2          # 写作
    USING_DEVICE = 3     # 使用手机
    HEAD_DOWN = 4        # 低头
    SLEEPING = 5         # 趴桌
    FOCUSED = 6          # 专注/听讲（兼容状态）
    DISTRACTED = 7       # 走神/东张西望（兼容状态）
    
    @classmethod
    def get_name(cls, state_id: int) -> str:
        """
        获取状态名称
        
        Args:
            state_id: 状态ID（整数）
            
        Returns:
            状态名称字符串，如果ID无效则返回"未知状态"
        """
        state_names = {
            cls.HAND_UP.value: "举手",
            cls.READING.value: "阅读",
            cls.WRITING.value: "写作",
            cls.USING_DEVICE.value: "使用手机",
            cls.HEAD_DOWN.value: "低头",
            cls.SLEEPING.value: "趴桌",
            cls.FOCUSED.value: "专注/听讲",
            cls.DISTRACTED.value: "走神/东张西望",
        }
        return state_names.get(state_id, "未知状态")
    
    @classmethod
    def get_all_states(cls) -> List['BehaviorState']:
        """
        获取所有状态列表
        
        Returns:
            包含所有BehaviorState枚举值的列表
        """
        return list(cls)
    
    @classmethod
    def get_color(cls, state: 'BehaviorState') -> Tuple[int, int, int]:
        """
        获取状态对应的RGB颜色（用于视频可视化）
        
        Args:
            state: BehaviorState枚举值
            
        Returns:
            RGB颜色元组 (R, G, B)，值范围0-255
            如果状态无效则返回白色 (255, 255, 255)
        """
        color_map = {
            cls.HAND_UP: (76, 175, 80),       # 绿色 - 举手
            cls.READING: (0, 188, 212),        # 青色 - 阅读
            cls.WRITING: (255, 235, 59),       # 黄色 - 写作
            cls.USING_DEVICE: (244, 67, 54),   # 红色 - 使用手机
            cls.HEAD_DOWN: (255, 152, 0),      # 橙色 - 低头
            cls.SLEEPING: (156, 39, 176),      # 紫色 - 趴桌
            cls.FOCUSED: (76, 175, 80),        # 绿色 - 专注（兼容）
            cls.DISTRACTED: (255, 152, 0),     # 橙色 - 走神（兼容）
        }
        return color_map.get(state, (255, 255, 255))
    
    @classmethod
    def get_gui_color(cls, state: 'BehaviorState') -> str:
        """
        获取状态对应的GUI十六进制颜色（用于GUI组件）
        
        Args:
            state: BehaviorState枚举值
            
        Returns:
            十六进制颜色字符串，如 '#4caf50'
            如果状态无效则返回灰色 '#cccccc'
        """
        gui_color_map = {
            cls.HAND_UP: '#4caf50',       # 绿色 - 举手
            cls.READING: '#00bcd4',        # 青色 - 阅读
            cls.WRITING: '#ffeb3b',        # 黄色 - 写作
            cls.USING_DEVICE: '#f44336',   # 红色 - 使用手机
            cls.HEAD_DOWN: '#ff9800',      # 橙色 - 低头
            cls.SLEEPING: '#9c27b0',       # 紫色 - 趴桌
            cls.FOCUSED: '#4caf50',        # 绿色 - 专注（兼容）
            cls.DISTRACTED: '#ff9800',     # 橙色 - 走神（兼容）
        }
        return gui_color_map.get(state, '#cccccc')
    
    @classmethod
    def get_english_name(cls, state: 'BehaviorState') -> str:
        """
        获取状态的英文名称（用于日志和导出）
        
        Args:
            state: BehaviorState枚举值
            
        Returns:
            状态的英文名称字符串
        """
        english_names = {
            cls.HAND_UP: "Hand Up",
            cls.READING: "Reading",
            cls.WRITING: "Writing",
            cls.USING_DEVICE: "Using Phone",
            cls.HEAD_DOWN: "Head Down",
            cls.SLEEPING: "Sleeping",
            cls.FOCUSED: "Focused",
            cls.DISTRACTED: "Distracted",
        }
        return english_names.get(state, "Unknown")
    
    @classmethod
    def from_class_id(cls, class_id: int) -> Optional['BehaviorState']:
        """
        从类别ID转换为BehaviorState（用于检测模型输出映射）
        
        Args:
            class_id: 检测模型输出的类别ID
            
        Returns:
            对应的BehaviorState枚举值，如果ID无效则返回None
        """
        try:
            return cls(class_id)
        except ValueError:
            return None
    
    @classmethod
    def is_attention_state(cls, state: 'BehaviorState') -> bool:
        """
        判断是否为专注状态（用于计算专注率）
        
        Args:
            state: BehaviorState枚举值
            
        Returns:
            True如果是专注状态，否则False
        """
        # 举手、阅读、写作、专注都视为积极参与课堂
        return state in (cls.HAND_UP, cls.READING, cls.WRITING, cls.FOCUSED)
