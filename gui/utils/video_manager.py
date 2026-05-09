"""
VideoManager - 视频管理器

管理视频流的打开、播放、暂停、停止等功能。
支持摄像头和视频文件两种视频源。
"""

import logging
import cv2
from typing import Optional
from PyQt5.QtCore import QObject, QTimer, pyqtSignal
from PyQt5.QtGui import QImage

# 配置日志
logger = logging.getLogger(__name__)


class VideoManager(QObject):
    """视频管理器
    
    管理视频流的播放控制，支持摄像头和视频文件。
    使用QTimer定时读取帧，通过信号发送给UI。
    
    Signals:
        frame_ready: 新帧准备好 (QImage)
        error_occurred: 错误发生 (str)
    """
    
    # 信号定义
    frame_ready = pyqtSignal(QImage)  # 新帧准备好
    error_occurred = pyqtSignal(str)  # 错误发生
    
    def __init__(self):
        """初始化视频管理器"""
        super().__init__()
        
        # 视频捕获对象
        self._capture: Optional[cv2.VideoCapture] = None
        
        # 定时器（用于定时读取帧）
        self._timer = QTimer()
        self._timer.timeout.connect(self._read_frame)
        
        # 状态标志
        self._is_running = False
        self._is_paused = False
        
        # 视频源信息
        self._source_type: Optional[str] = None  # 'camera' or 'file'
        self._source_info: Optional[str] = None  # 摄像头ID或文件路径
        
        logger.info("VideoManager初始化完成")
    
    def open_camera(self, camera_id: int = 0) -> bool:
        """打开摄像头
        
        Args:
            camera_id: 摄像头ID（默认0为默认摄像头）
            
        Returns:
            是否成功打开
        """
        try:
            logger.info(f"尝试打开摄像头: ID={camera_id}")
            
            # 释放之前的资源
            self.release()
            
            # 打开摄像头
            self._capture = cv2.VideoCapture(camera_id)
            
            if not self._capture.isOpened():
                error_msg = f"无法打开摄像头 (ID: {camera_id})"
                logger.error(error_msg)
                self.error_occurred.emit(error_msg)
                return False
            
            # 设置视频源信息
            self._source_type = 'camera'
            self._source_info = str(camera_id)
            
            logger.info(f"摄像头打开成功: ID={camera_id}")
            return True
            
        except Exception as e:
            error_msg = f"打开摄像头失败: {str(e)}"
            logger.error(error_msg, exc_info=True)
            self.error_occurred.emit(error_msg)
            return False
    
    def open_video_file(self, file_path: str) -> bool:
        """打开视频文件
        
        Args:
            file_path: 视频文件路径
            
        Returns:
            是否成功打开
        """
        try:
            logger.info(f"尝试打开视频文件: {file_path}")
            
            # 释放之前的资源
            self.release()
            
            # 打开视频文件
            self._capture = cv2.VideoCapture(file_path)
            
            if not self._capture.isOpened():
                error_msg = f"无法打开视频文件: {file_path}"
                logger.error(error_msg)
                self.error_occurred.emit(error_msg)
                return False
            
            # 设置视频源信息
            self._source_type = 'file'
            self._source_info = file_path
            
            # 获取视频信息
            fps = self._capture.get(cv2.CAP_PROP_FPS)
            frame_count = int(self._capture.get(cv2.CAP_PROP_FRAME_COUNT))
            width = int(self._capture.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(self._capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
            
            logger.info(f"视频文件打开成功: {file_path}")
            logger.info(f"视频信息: {width}x{height}, {fps}fps, {frame_count}帧")
            return True
            
        except Exception as e:
            error_msg = f"打开视频文件失败: {str(e)}"
            logger.error(error_msg, exc_info=True)
            self.error_occurred.emit(error_msg)
            return False
    
    def start(self):
        """开始播放视频
        
        启动定时器，开始读取视频帧。
        """
        if not self._capture or not self._capture.isOpened():
            error_msg = "无法开始播放：视频源未打开"
            logger.warning(error_msg)
            self.error_occurred.emit(error_msg)
            return
        
        self._is_running = True
        self._is_paused = False
        
        # 启动定时器（约30fps）
        self._timer.start(33)
        
        logger.info(f"开始播放视频: {self._source_type} - {self._source_info}")
    
    def stop(self):
        """停止播放视频
        
        停止定时器，停止读取视频帧。
        """
        self._is_running = False
        self._is_paused = False
        self._timer.stop()
        
        logger.info("停止播放视频")
    
    def pause(self):
        """暂停播放视频
        
        暂停定时器，保持当前帧。
        """
        if not self._is_running:
            logger.warning("无法暂停：视频未在播放")
            return
        
        self._is_paused = True
        self._timer.stop()
        
        logger.info("暂停播放视频")
    
    def resume(self):
        """恢复播放视频
        
        恢复定时器，继续读取视频帧。
        """
        if not self._is_running:
            logger.warning("无法恢复：视频未在播放")
            return
        
        if not self._is_paused:
            logger.warning("无法恢复：视频未暂停")
            return
        
        self._is_paused = False
        self._timer.start(33)
        
        logger.info("恢复播放视频")
    
    def _read_frame(self):
        """读取视频帧（内部方法）
        
        从视频源读取一帧，转换为QImage并发送信号。
        """
        if not self._capture or not self._capture.isOpened():
            self.stop()
            error_msg = "视频源已关闭"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return
        
        try:
            # 读取一帧
            ret, frame = self._capture.read()
            
            if not ret:
                # 视频结束或读取错误
                self.stop()
                
                if self._source_type == 'file':
                    logger.info("视频文件播放完毕")
                    self.error_occurred.emit("视频播放完毕")
                else:
                    error_msg = "视频帧读取失败"
                    logger.error(error_msg)
                    self.error_occurred.emit(error_msg)
                return
            
            # 转换颜色空间：BGR -> RGB
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # 获取帧信息
            height, width, channels = frame_rgb.shape
            bytes_per_line = channels * width
            
            # 转换为QImage
            q_image = QImage(
                frame_rgb.data,
                width,
                height,
                bytes_per_line,
                QImage.Format_RGB888
            )
            
            # 发送信号
            self.frame_ready.emit(q_image)
            
        except Exception as e:
            error_msg = f"读取视频帧时发生错误: {str(e)}"
            logger.error(error_msg, exc_info=True)
            self.error_occurred.emit(error_msg)
            self.stop()
    
    def release(self):
        """释放视频资源
        
        停止播放并释放视频捕获对象。
        """
        # 停止播放
        try:
            self.stop()
        except RuntimeError:
            # Qt对象可能已被删除，忽略错误
            pass
        
        # 释放视频捕获对象
        if self._capture:
            self._capture.release()
            self._capture = None
            logger.info("视频资源已释放")
        
        # 重置状态
        self._source_type = None
        self._source_info = None
    
    def is_running(self) -> bool:
        """检查视频是否正在播放
        
        Returns:
            是否正在播放
        """
        return self._is_running and not self._is_paused
    
    def is_paused(self) -> bool:
        """检查视频是否已暂停
        
        Returns:
            是否已暂停
        """
        return self._is_paused
    
    def get_source_info(self) -> tuple:
        """获取视频源信息
        
        Returns:
            (source_type, source_info): 视频源类型和信息
        """
        return self._source_type, self._source_info
    
    def __del__(self):
        """析构函数：确保资源被释放"""
        try:
            self.release()
        except RuntimeError:
            # Qt对象可能已被删除，忽略错误
            pass
