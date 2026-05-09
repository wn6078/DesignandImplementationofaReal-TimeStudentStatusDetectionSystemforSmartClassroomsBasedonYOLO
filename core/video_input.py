"""
视频输入模块 - 管理视频源的初始化与帧读取
"""
import cv2
import numpy as np
from typing import Tuple, Optional
import logging

from utils.exceptions import VideoInputException


class VideoInputModule:
    """视频输入模块 - 管理视频源（摄像头/视频文件）的初始化与切换"""
    
    def __init__(self):
        """初始化视频输入模块"""
        self.video_source: Optional[cv2.VideoCapture] = None
        self.source_type: Optional[str] = None  # 'camera' or 'file'
        self.fps: float = 0
        self.frame_width: int = 0
        self.frame_height: int = 0
        self.total_frames: int = 0
        self.logger = logging.getLogger(__name__)
    
    def open_camera(self, camera_id: int = 0) -> bool:
        """打开摄像头
        
        Args:
            camera_id: 摄像头设备ID，默认为0
            
        Returns:
            bool: 是否成功打开摄像头
        """
        try:
            # 释放已有资源
            if self.video_source is not None:
                self.release()
            
            # 打开摄像头
            self.video_source = cv2.VideoCapture(camera_id)
            
            if not self.video_source.isOpened():
                self.logger.error(f"Failed to open camera with ID: {camera_id}")
                return False
            
            # 设置视频源类型
            self.source_type = 'camera'
            
            # 获取视频信息
            self.fps = self.video_source.get(cv2.CAP_PROP_FPS)
            self.frame_width = int(self.video_source.get(cv2.CAP_PROP_FRAME_WIDTH))
            self.frame_height = int(self.video_source.get(cv2.CAP_PROP_FRAME_HEIGHT))
            self.total_frames = 0  # 摄像头没有总帧数
            
            self.logger.info(f"Camera {camera_id} opened successfully: {self.frame_width}x{self.frame_height} @ {self.fps}fps")
            return True
            
        except Exception as e:
            self.logger.error(f"Error opening camera {camera_id}: {str(e)}")
            return False
    
    def open_video_file(self, file_path: str) -> bool:
        """打开视频文件
        
        Args:
            file_path: 视频文件路径
            
        Returns:
            bool: 是否成功打开视频文件
        """
        try:
            # 释放已有资源
            if self.video_source is not None:
                self.release()
            
            # 打开视频文件
            self.video_source = cv2.VideoCapture(file_path)
            
            if not self.video_source.isOpened():
                self.logger.error(f"Failed to open video file: {file_path}")
                return False
            
            # 设置视频源类型
            self.source_type = 'file'
            
            # 获取视频信息
            self.fps = self.video_source.get(cv2.CAP_PROP_FPS)
            self.frame_width = int(self.video_source.get(cv2.CAP_PROP_FRAME_WIDTH))
            self.frame_height = int(self.video_source.get(cv2.CAP_PROP_FRAME_HEIGHT))
            self.total_frames = int(self.video_source.get(cv2.CAP_PROP_FRAME_COUNT))
            
            self.logger.info(f"Video file opened successfully: {file_path}")
            self.logger.info(f"Video info: {self.frame_width}x{self.frame_height} @ {self.fps}fps, {self.total_frames} frames")
            return True
            
        except Exception as e:
            self.logger.error(f"Error opening video file {file_path}: {str(e)}")
            return False
    
    def read_frame(self) -> Tuple[bool, Optional[np.ndarray]]:
        """读取一帧
        
        Returns:
            Tuple[bool, Optional[np.ndarray]]: (是否成功读取, 帧图像数据)
                - 成功时返回 (True, frame)
                - 失败时返回 (False, None)
        """
        if self.video_source is None or not self.video_source.isOpened():
            self.logger.warning("Attempted to read frame from unopened video source")
            return False, None
        
        try:
            success, frame = self.video_source.read()
            
            if not success:
                self.logger.debug("Failed to read frame from video source")
                return False, None
            
            return True, frame
            
        except Exception as e:
            self.logger.error(f"Error reading frame: {str(e)}")
            return False, None
    
    def get_video_info(self) -> dict:
        """获取视频信息
        
        Returns:
            dict: 包含 fps, width, height, total_frames, source_type 等信息
        """
        return {
            'fps': self.fps,
            'width': self.frame_width,
            'height': self.frame_height,
            'total_frames': self.total_frames,
            'source_type': self.source_type
        }
    
    def release(self) -> None:
        """释放视频资源"""
        if self.video_source is not None:
            self.video_source.release()
            self.video_source = None
            self.source_type = None
            self.fps = 0
            self.frame_width = 0
            self.frame_height = 0
            self.total_frames = 0
            self.logger.info("Video source released")
    
    def is_opened(self) -> bool:
        """检查视频源是否已打开
        
        Returns:
            bool: 视频源是否已打开
        """
        return self.video_source is not None and self.video_source.isOpened()
