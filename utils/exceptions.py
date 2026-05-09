# -*- coding: utf-8 -*-
"""
自定义异常类模块

定义系统中使用的各种自定义异常类，用于更精确的错误处理和分类。
"""


class AnalysisSystemException(Exception):
    """系统基础异常类
    
    所有系统自定义异常的基类，用于统一异常处理。
    """
    
    def __init__(self, message: str = "系统异常"):
        self.message = message
        super().__init__(self.message)


class VideoInputException(AnalysisSystemException):
    """视频输入异常
    
    用于视频源打开失败、帧读取失败等视频输入相关的异常。
    """
    
    def __init__(self, message: str = "视频输入异常"):
        super().__init__(message)


class ConfigException(AnalysisSystemException):
    """配置异常
    
    用于配置文件加载失败、配置格式错误等配置相关的异常。
    """
    
    def __init__(self, message: str = "配置异常"):
        super().__init__(message)


class DatabaseException(AnalysisSystemException):
    """数据库异常
    
    用于数据库连接失败、查询错误等数据库相关的异常。
    """
    
    def __init__(self, message: str = "数据库异常"):
        super().__init__(message)


class DetectionException(AnalysisSystemException):
    """检测模块异常
    
    用于检测模型加载失败、检测过程错误等检测相关的异常。
    """
    
    def __init__(self, message: str = "检测模块异常"):
        super().__init__(message)


class TrackingException(AnalysisSystemException):
    """跟踪模块异常
    
    用于跟踪器初始化失败、跟踪更新错误等跟踪相关的异常。
    """
    
    def __init__(self, message: str = "跟踪模块异常"):
        super().__init__(message)


class AnalysisException(AnalysisSystemException):
    """分析模块异常
    
    用于分析数据处理失败、统计计算错误等分析相关的异常。
    """
    
    def __init__(self, message: str = "分析模块异常"):
        super().__init__(message)


# 稳定性优化专用异常类 - 需求 4.1, 4.2, 4.3, 4.4

class ModelLoadError(AnalysisSystemException):
    """模型加载失败异常
    
    用于YOLO11模型文件损坏、路径错误、权限问题等模型加载相关的异常。
    需求 4.1: 当模型加载失败时，系统应抛出ModelLoadError异常并显示具体错误信息
    """
    
    def __init__(self, message: str = "模型加载失败", model_path: str = None, error_details: str = None):
        self.model_path = model_path
        self.error_details = error_details
        
        full_message = message
        if model_path:
            full_message += f" - 模型路径: {model_path}"
        if error_details:
            full_message += f" - 详细信息: {error_details}"
            
        super().__init__(full_message)


class VideoFileError(AnalysisSystemException):
    """视频文件错误异常
    
    用于视频文件无法打开、格式不支持、文件损坏等视频文件相关的异常。
    需求 4.2: 当视频文件无法打开时，系统应抛出VideoFileError异常并提示文件路径问题
    """
    
    def __init__(self, message: str = "视频文件错误", file_path: str = None, error_code: int = None):
        self.file_path = file_path
        self.error_code = error_code
        
        full_message = message
        if file_path:
            full_message += f" - 文件路径: {file_path}"
        if error_code is not None:
            full_message += f" - 错误代码: {error_code}"
            
        super().__init__(full_message)


class DatabaseError(AnalysisSystemException):
    """数据库操作错误异常
    
    用于数据库连接失败、磁盘空间不足、权限问题、SQL执行错误等数据库相关的异常。
    需求 4.3: 当数据库连接失败时，系统应抛出DatabaseError异常并显示连接状态
    """
    
    def __init__(self, message: str = "数据库操作错误", db_path: str = None, operation: str = None, sql_error: str = None):
        self.db_path = db_path
        self.operation = operation
        self.sql_error = sql_error
        
        full_message = message
        if db_path:
            full_message += f" - 数据库路径: {db_path}"
        if operation:
            full_message += f" - 操作类型: {operation}"
        if sql_error:
            full_message += f" - SQL错误: {sql_error}"
            
        super().__init__(full_message)


class DetectionError(AnalysisSystemException):
    """检测过程错误异常
    
    用于目标检测推理过程中的错误、模型推理失败、输入数据格式错误等检测相关的异常。
    需求 4.4: 当检测过程中出现错误时，系统应抛出DetectionError异常并保存错误上下文
    """
    
    def __init__(self, message: str = "检测过程错误", frame_info: dict = None, model_info: dict = None, context: dict = None):
        self.frame_info = frame_info or {}
        self.model_info = model_info or {}
        self.context = context or {}
        
        full_message = message
        if self.frame_info:
            full_message += f" - 帧信息: {self.frame_info}"
        if self.model_info:
            full_message += f" - 模型信息: {self.model_info}"
        if self.context:
            full_message += f" - 上下文: {self.context}"
            
        super().__init__(full_message)


class ThreadCommunicationError(AnalysisSystemException):
    """线程通信错误异常
    
    用于线程间通信失败、信号传递错误、线程同步问题等线程通信相关的异常。
    需求 6.5: 当线程间通信发生错误时，系统应能够检测并处理通信异常
    """
    
    def __init__(self, message: str = "线程通信错误", thread_name: str = None, 
                 error_count: int = 0, context: dict = None):
        self.thread_name = thread_name
        self.error_count = error_count
        self.context = context or {}
        
        full_message = message
        if thread_name:
            full_message += f" - 线程名称: {thread_name}"
        if error_count > 0:
            full_message += f" - 错误次数: {error_count}"
        if self.context:
            full_message += f" - 上下文: {self.context}"
            
        super().__init__(full_message)
