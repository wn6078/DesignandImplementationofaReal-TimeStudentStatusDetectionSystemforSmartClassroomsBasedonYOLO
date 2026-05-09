# -*- coding: utf-8 -*-
"""
行为检测异常类模块

定义行为变化检测相关的异常类。
"""


class BehaviorDetectionError(Exception):
    """行为检测基础异常"""
    pass


class DetectionConfigError(BehaviorDetectionError):
    """配置错误"""
    pass


class DetectionDataError(BehaviorDetectionError):
    """数据错误"""
    pass


class DetectionTimerError(BehaviorDetectionError):
    """定时器错误"""
    pass


class DetectionInitError(BehaviorDetectionError):
    """初始化错误"""
    pass
