# -*- coding: utf-8 -*-
"""
视频处理线程模块

提供视频帧处理的多线程实现，将计算密集型任务从UI线程分离。
需求 1.1: 将视频帧处理任务移至工作线程
需求 1.2: 保持UI线程响应状态
需求 1.4: 通过信号安全地更新UI显示
需求 1.5: 通过信号机制向UI线程报告错误
"""

import time
import logging
from typing import Optional, List, Dict, Any
import numpy as np
import cv2
from PyQt5.QtCore import QThread, pyqtSignal

from core.video_input import VideoInputModule
from core.detection_result import DetectionResult
from core.memory_manager import MemoryManager
from utils.exceptions import VideoFileError, DetectionError
from utils.exception_handler import ExceptionHandler


class VideoProcessingThread(QThread):
    """视频处理线程
    
    继承自QThread，负责视频帧处理和目标检测。
    实现需求 1.1: 将视频帧处理任务移至工作线程
    实现需求 1.4: 通过信号安全地更新UI显示
    实现需求 1.5: 通过信号机制向UI线程报告错误
    """
    
    # 信号定义 - 用于线程安全的UI通信
    frame_processed = pyqtSignal(np.ndarray, list)  # 处理后的帧和检测结果
    error_occurred = pyqtSignal(str)  # 错误信号
    progress_updated = pyqtSignal(int)  # 进度信号 (0-100)
    processing_started = pyqtSignal()  # 处理开始信号
    processing_finished = pyqtSignal()  # 处理完成信号
    fps_updated = pyqtSignal(float)  # FPS更新信号
    
    def __init__(self, model_manager: 'ModelManager', 
                 exception_handler: Optional[ExceptionHandler] = None,
                 memory_manager: Optional[MemoryManager] = None):
        """初始化视频处理线程
        
        Args:
            model_manager: 模型管理器实例
            exception_handler: 异常处理器实例
            memory_manager: 内存管理器实例
        """
        super().__init__()
        
        # 核心组件
        self.model_manager = model_manager
        self.video_input = VideoInputModule()
        self.exception_handler = exception_handler
        self.memory_manager = memory_manager or MemoryManager()
        self.logger = logging.getLogger(__name__)
        
        # 线程控制
        self.is_running = False
        self.should_stop = False
        self.video_path = ""
        self.is_camera = False
        self.camera_id = 0
        
        # 处理状态
        self.current_frame = 0
        self.total_frames = 0
        self.fps_counter = 0
        self.fps_start_time = 0
        self.last_fps_update = 0
        
        # 性能监控
        self.frame_times = []
        self.detection_times = []
        self.max_time_samples = 30  # 保留最近30帧的时间数据
        
        # 错误处理
        self.consecutive_errors = 0
        self.max_consecutive_errors = 5
        
        # 内存管理
        self.current_video_id = None  # 当前视频的唯一标识
        self.frame_cache_prefix = "frame_"
        
        # 连接内存管理器信号
        if self.memory_manager:
            self.memory_manager.memory_warning.connect(self._on_memory_warning)
            self.memory_manager.cache_cleared.connect(self._on_cache_cleared)
        
    def set_video_path(self, path: str) -> None:
        """设置视频文件路径
        
        需求 1.1: 准备视频处理任务参数
        需求 5.3: 切换视频文件时清理前一个视频的所有缓存数据
        
        Args:
            path: 视频文件路径
        """
        # 清理前一个视频的缓存
        if self.current_video_id and self.memory_manager:
            old_prefix = f"{self.frame_cache_prefix}{self.current_video_id}_"
            cleared_count = self.memory_manager.clear_pixmaps_by_prefix(old_prefix)
            if cleared_count > 0:
                self.logger.info(f"切换视频时清理了 {cleared_count} 个缓存帧")
        
        self.video_path = path
        self.is_camera = False
        
        # 生成新的视频ID
        import hashlib
        self.current_video_id = hashlib.md5(path.encode()).hexdigest()[:8]
        
        self.logger.info(f"设置视频文件路径: {path}, 视频ID: {self.current_video_id}")
    
    def set_camera(self, camera_id: int = 0) -> None:
        """设置摄像头输入
        
        需求 5.3: 切换视频文件时清理前一个视频的所有缓存数据
        
        Args:
            camera_id: 摄像头设备ID
        """
        # 清理前一个视频的缓存
        if self.current_video_id and self.memory_manager:
            old_prefix = f"{self.frame_cache_prefix}{self.current_video_id}_"
            cleared_count = self.memory_manager.clear_pixmaps_by_prefix(old_prefix)
            if cleared_count > 0:
                self.logger.info(f"切换到摄像头时清理了 {cleared_count} 个缓存帧")
        
        self.camera_id = camera_id
        self.is_camera = True
        
        # 生成摄像头ID
        self.current_video_id = f"camera_{camera_id}"
        
        self.logger.info(f"设置摄像头输入: {camera_id}, 视频ID: {self.current_video_id}")
    
    def run(self) -> None:
        """线程主执行函数
        
        需求 1.1: 在工作线程中执行视频帧处理
        需求 1.4: 通过信号安全地更新UI显示
        需求 1.5: 通过信号机制向UI线程报告错误
        """
        try:
            self.logger.info("视频处理线程开始运行")
            self.is_running = True
            self.should_stop = False
            self.consecutive_errors = 0
            
            # 发射处理开始信号
            self.processing_started.emit()
            
            # 初始化视频输入
            if not self._initialize_video_input():
                return
            
            # 初始化性能监控
            self._initialize_performance_monitoring()
            
            # 主处理循环
            self._main_processing_loop()
            
        except Exception as e:
            self._handle_critical_error(e, "视频处理线程运行时发生严重错误")
        finally:
            self._cleanup_resources()
            self.is_running = False
            self.processing_finished.emit()
            self.logger.info("视频处理线程已结束")
    
    def stop_processing(self) -> None:
        """停止视频处理
        
        线程安全的停止机制
        """
        self.logger.info("请求停止视频处理")
        self.should_stop = True
    
    def _initialize_video_input(self) -> bool:
        """初始化视频输入
        
        Returns:
            bool: 初始化是否成功
        """
        try:
            success = False
            
            if self.is_camera:
                success = self.video_input.open_camera(self.camera_id)
                if not success:
                    raise VideoFileError(
                        f"无法打开摄像头 {self.camera_id}",
                        file_path=f"camera:{self.camera_id}",
                        error_code="CAMERA_OPEN_FAILED"
                    )
            else:
                success = self.video_input.open_video_file(self.video_path)
                if not success:
                    raise VideoFileError(
                        f"无法打开视频文件 {self.video_path}",
                        file_path=self.video_path,
                        error_code="FILE_OPEN_FAILED"
                    )
            
            # 获取视频信息
            video_info = self.video_input.get_video_info()
            self.total_frames = video_info.get('total_frames', 0)
            
            self.logger.info(f"视频输入初始化成功: {video_info}")
            return True
            
        except VideoFileError as e:
            self._handle_video_error(e)
            return False
        except Exception as e:
            self._handle_critical_error(e, "初始化视频输入时发生错误")
            return False
    
    def _initialize_performance_monitoring(self) -> None:
        """初始化性能监控"""
        self.fps_counter = 0
        self.fps_start_time = time.time()
        self.last_fps_update = self.fps_start_time
        self.frame_times.clear()
        self.detection_times.clear()
    
    def _main_processing_loop(self) -> None:
        """主处理循环"""
        while not self.should_stop:
            frame_start_time = time.time()
            
            try:
                # 读取帧
                success, frame = self.video_input.read_frame()
                if not success:
                    if self.is_camera:
                        # 摄像头读取失败，短暂等待后继续
                        self.msleep(33)  # ~30fps
                        continue
                    else:
                        # 视频文件读取完毕
                        self.logger.info("视频文件处理完成")
                        break
                
                # 处理帧
                detection_results = self._process_frame(frame)
                
                # 发射处理结果信号
                self.frame_processed.emit(frame, detection_results)
                
                # 及时清理帧相关的内存
                self._cleanup_frame_memory()
                
                # 更新进度
                self._update_progress()
                
                # 更新性能统计
                self._update_performance_stats(frame_start_time)
                
                # 重置错误计数
                self.consecutive_errors = 0
                
            except DetectionError as e:
                self._handle_detection_error(e)
            except Exception as e:
                self._handle_frame_error(e)
            
            # 检查是否需要停止
            if self.should_stop:
                break
    
    def _process_frame(self, frame: np.ndarray) -> List[DetectionResult]:
        """处理单帧
        
        Args:
            frame: 输入帧
            
        Returns:
            List[DetectionResult]: 检测结果列表
            
        Raises:
            DetectionError: 检测过程中发生错误
        """
        try:
            detection_start_time = time.time()
            
            # 检查模型是否准备就绪
            if not self.model_manager.is_model_ready():
                raise DetectionError(
                    "模型未准备就绪",
                    frame_info={'shape': frame.shape},
                    model_info={'ready': False}
                )
            
            # 执行检测
            detection_results = self.model_manager.predict(frame)
            
            # 记录检测时间
            detection_time = time.time() - detection_start_time
            self.detection_times.append(detection_time)
            if len(self.detection_times) > self.max_time_samples:
                self.detection_times.pop(0)
            
            return detection_results
            
        except Exception as e:
            raise DetectionError(
                f"帧检测失败: {str(e)}",
                frame_info={
                    'shape': frame.shape if frame is not None else None,
                    'frame_number': self.current_frame
                },
                model_info={
                    'ready': self.model_manager.is_model_ready() if self.model_manager else False
                },
                context={'original_error': str(e)}
            )
    
    def _update_progress(self) -> None:
        """更新处理进度"""
        self.current_frame += 1
        
        if self.total_frames > 0:
            progress = int((self.current_frame / self.total_frames) * 100)
            self.progress_updated.emit(progress)
    
    def _update_performance_stats(self, frame_start_time: float) -> None:
        """更新性能统计
        
        Args:
            frame_start_time: 帧处理开始时间
        """
        # 记录帧处理时间
        frame_time = time.time() - frame_start_time
        self.frame_times.append(frame_time)
        if len(self.frame_times) > self.max_time_samples:
            self.frame_times.pop(0)
        
        # 更新FPS计数
        self.fps_counter += 1
        current_time = time.time()
        
        # 每秒更新一次FPS
        if current_time - self.last_fps_update >= 1.0:
            elapsed_time = current_time - self.fps_start_time
            if elapsed_time > 0:
                fps = self.fps_counter / elapsed_time
                self.fps_updated.emit(fps)
            
            # 重置计数器
            self.fps_counter = 0
            self.fps_start_time = current_time
            self.last_fps_update = current_time
    
    def _handle_video_error(self, error: VideoFileError) -> None:
        """处理视频文件错误
        
        Args:
            error: 视频文件错误
        """
        error_msg = f"视频输入错误: {str(error)}"
        self.logger.error(error_msg)
        
        if self.exception_handler:
            self.exception_handler.handle_exception(
                error, "VideoProcessingThread._initialize_video_input"
            )
        
        self.error_occurred.emit(error_msg)
    
    def _handle_detection_error(self, error: DetectionError) -> None:
        """处理检测错误
        
        Args:
            error: 检测错误
        """
        self.consecutive_errors += 1
        error_msg = f"检测错误 (连续第{self.consecutive_errors}次): {str(error)}"
        
        self.logger.warning(error_msg)
        
        if self.exception_handler:
            self.exception_handler.handle_exception(
                error, "VideoProcessingThread._process_frame"
            )
        
        # 如果连续错误过多，停止处理
        if self.consecutive_errors >= self.max_consecutive_errors:
            critical_msg = f"连续检测错误达到{self.max_consecutive_errors}次，停止处理"
            self.logger.error(critical_msg)
            self.error_occurred.emit(critical_msg)
            self.should_stop = True
        else:
            # 发射警告信号但继续处理
            self.error_occurred.emit(error_msg)
    
    def _handle_frame_error(self, error: Exception) -> None:
        """处理帧处理错误
        
        Args:
            error: 帧处理错误
        """
        self.consecutive_errors += 1
        error_msg = f"帧处理错误 (连续第{self.consecutive_errors}次): {str(error)}"
        
        self.logger.error(error_msg)
        
        if self.exception_handler:
            self.exception_handler.handle_exception(
                error, "VideoProcessingThread._main_processing_loop"
            )
        
        # 如果连续错误过多，停止处理
        if self.consecutive_errors >= self.max_consecutive_errors:
            critical_msg = f"连续帧处理错误达到{self.max_consecutive_errors}次，停止处理"
            self.logger.error(critical_msg)
            self.error_occurred.emit(critical_msg)
            self.should_stop = True
        else:
            self.error_occurred.emit(error_msg)
    
    def _handle_critical_error(self, error: Exception, context: str) -> None:
        """处理严重错误
        
        Args:
            error: 异常对象
            context: 错误上下文
        """
        error_msg = f"{context}: {str(error)}"
        self.logger.error(error_msg)
        
        if self.exception_handler:
            self.exception_handler.handle_exception(error, context)
        
        self.error_occurred.emit(error_msg)
        self.should_stop = True
    
    def _cleanup_resources(self) -> None:
        """清理资源
        
        需求 5.3: 切换视频文件时清理前一个视频的所有缓存数据
        """
        try:
            if self.video_input:
                self.video_input.release()
                self.logger.info("视频输入资源已释放")
            
            # 清理当前视频的所有缓存
            if self.current_video_id and self.memory_manager:
                video_prefix = f"{self.frame_cache_prefix}{self.current_video_id}_"
                cleared_count = self.memory_manager.clear_pixmaps_by_prefix(video_prefix)
                if cleared_count > 0:
                    self.logger.info(f"清理视频缓存: {cleared_count} 个对象")
                
                # 强制清理内存
                cleanup_stats = self.memory_manager.force_cleanup()
                self.logger.info(f"强制内存清理完成: {cleanup_stats}")
                
        except Exception as e:
            self.logger.warning(f"清理资源时出错: {str(e)}")
    
    def _cleanup_frame_memory(self) -> None:
        """清理帧相关的内存
        
        需求 5.2: 视频帧处理完成后立即清理相关的图像对象
        """
        if not self.memory_manager:
            return
        
        try:
            # 清理旧的帧缓存（保留最近几帧）
            current_frame_key = f"{self.frame_cache_prefix}{self.current_video_id}_{self.current_frame}"
            
            # 清理超过5帧之前的缓存
            frames_to_keep = 5
            for i in range(max(0, self.current_frame - frames_to_keep)):
                old_frame_key = f"{self.frame_cache_prefix}{self.current_video_id}_{i}"
                self.memory_manager.clear_pixmap(old_frame_key)
            
        except Exception as e:
            self.logger.warning(f"清理帧内存时出错: {str(e)}")
    
    def _on_memory_warning(self, memory_mb: float) -> None:
        """处理内存警告信号
        
        Args:
            memory_mb: 当前内存使用量(MB)
        """
        self.logger.warning(f"收到内存警告: {memory_mb:.1f}MB")
        
        # 可以在这里实现额外的内存清理策略
        # 例如降低处理质量、跳过某些帧等
    
    def _on_cache_cleared(self, cleared_count: int) -> None:
        """处理缓存清理信号
        
        Args:
            cleared_count: 清理的缓存项目数
        """
        self.logger.info(f"缓存已清理: {cleared_count} 个项目")
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """获取内存统计信息
        
        Returns:
            Dict[str, Any]: 内存统计数据
        """
        if not self.memory_manager:
            return {}
        
        memory_usage = self.memory_manager.get_memory_usage()
        cache_info = self.memory_manager.get_cache_info()
        
        return {
            'memory_usage': memory_usage,
            'cache_info': cache_info,
            'current_video_id': self.current_video_id,
            'current_frame': self.current_frame
        }
    
    def force_memory_cleanup(self) -> Dict[str, int]:
        """强制内存清理
        
        Returns:
            Dict[str, int]: 清理统计信息
        """
        if not self.memory_manager:
            return {}
        
        return self.memory_manager.force_cleanup()
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计信息
        
        Returns:
            Dict[str, Any]: 性能统计数据
        """
        stats = {
            'current_frame': self.current_frame,
            'total_frames': self.total_frames,
            'consecutive_errors': self.consecutive_errors,
            'is_running': self.is_running
        }
        
        # 添加帧处理时间统计
        if self.frame_times:
            stats['frame_processing'] = {
                'avg_time': sum(self.frame_times) / len(self.frame_times),
                'min_time': min(self.frame_times),
                'max_time': max(self.frame_times),
                'sample_count': len(self.frame_times)
            }
        
        # 添加检测时间统计
        if self.detection_times:
            stats['detection'] = {
                'avg_time': sum(self.detection_times) / len(self.detection_times),
                'min_time': min(self.detection_times),
                'max_time': max(self.detection_times),
                'sample_count': len(self.detection_times)
            }
        
        return stats
    
    def is_processing(self) -> bool:
        """检查是否正在处理
        
        Returns:
            bool: 是否正在处理
        """
        return self.is_running and not self.should_stop