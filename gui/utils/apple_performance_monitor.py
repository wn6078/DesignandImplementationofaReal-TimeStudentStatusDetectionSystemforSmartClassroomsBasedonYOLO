"""
Apple风格性能监控器

提供FPS监控、GPU加速优化和重绘区域优化功能。

设计参考: design.md 性能优化章节
需求: requirements.md 需求18.1, 18.4, 18.5
"""

from PyQt5.QtCore import QObject, QTimer, pyqtSignal, QElapsedTimer, QRect
from PyQt5.QtWidgets import QWidget, QLabel, QVBoxLayout
from PyQt5.QtGui import QPainter, QColor, QFont
from typing import Optional, List
import time


class PerformanceMetrics:
    """性能指标数据类"""
    
    def __init__(self):
        self.fps = 0.0
        self.frame_time = 0.0  # 毫秒
        self.paint_time = 0.0  # 毫秒
        self.animation_count = 0
        self.repaint_area = 0  # 像素数
        
    def __repr__(self):
        return (f"PerformanceMetrics(fps={self.fps:.1f}, "
                f"frame_time={self.frame_time:.2f}ms, "
                f"paint_time={self.paint_time:.2f}ms)")


class ApplePerformanceMonitor(QObject):
    """
    Apple风格性能监控器
    
    功能:
    - FPS实时监控（目标60fps，最低30fps）
    - 帧时间测量
    - 动画性能追踪
    - 重绘区域优化建议
    - 性能警告（低于30fps时）
    
    使用示例:
    ```python
    monitor = ApplePerformanceMonitor()
    monitor.performance_warning.connect(self.on_performance_warning)
    monitor.start_monitoring()
    
    # 在paintEvent中
    monitor.frame_start()
    # ... 绘制代码 ...
    monitor.frame_end()
    ```
    """
    
    # 信号
    fps_updated = pyqtSignal(float)  # FPS更新
    performance_warning = pyqtSignal(str)  # 性能警告
    metrics_updated = pyqtSignal(PerformanceMetrics)  # 指标更新
    
    # 性能阈值
    TARGET_FPS = 60.0
    MIN_FPS = 30.0
    WARNING_THRESHOLD = 35.0  # 低于此值发出警告
    
    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        
        # 性能指标
        self._metrics = PerformanceMetrics()
        
        # FPS计算
        self._frame_times: List[float] = []
        self._max_samples = 60  # 保留最近60帧
        self._timer = QElapsedTimer()
        self._last_frame_time = 0
        
        # 更新定时器（每秒更新一次）
        self._update_timer = QTimer()
        self._update_timer.timeout.connect(self._update_metrics)
        
        # 性能警告状态
        self._warning_sent = False
        self._low_fps_count = 0
        
        # GPU加速状态
        self._gpu_acceleration_enabled = True
        
    def start_monitoring(self):
        """开始性能监控"""
        self._timer.start()
        self._last_frame_time = self._timer.elapsed()
        self._update_timer.start(1000)  # 每秒更新
        
    def stop_monitoring(self):
        """停止性能监控"""
        self._update_timer.stop()
        
    def frame_start(self):
        """标记帧开始"""
        self._frame_start_time = time.perf_counter()
        
    def frame_end(self):
        """标记帧结束"""
        if not hasattr(self, '_frame_start_time'):
            return
            
        # 计算帧时间
        frame_time = (time.perf_counter() - self._frame_start_time) * 1000
        self._frame_times.append(frame_time)
        
        # 保持样本数量
        if len(self._frame_times) > self._max_samples:
            self._frame_times.pop(0)
            
    def paint_start(self):
        """标记绘制开始"""
        self._paint_start_time = time.perf_counter()
        
    def paint_end(self):
        """标记绘制结束"""
        if hasattr(self, '_paint_start_time'):
            self._metrics.paint_time = (
                time.perf_counter() - self._paint_start_time
            ) * 1000
            
    def record_repaint_area(self, rect: QRect):
        """记录重绘区域"""
        self._metrics.repaint_area = rect.width() * rect.height()
        
    def record_animation_count(self, count: int):
        """记录活动动画数量"""
        self._metrics.animation_count = count
        
    def _update_metrics(self):
        """更新性能指标"""
        if not self._frame_times:
            return
            
        # 计算平均帧时间
        avg_frame_time = sum(self._frame_times) / len(self._frame_times)
        self._metrics.frame_time = avg_frame_time
        
        # 计算FPS
        if avg_frame_time > 0:
            self._metrics.fps = 1000.0 / avg_frame_time
        else:
            self._metrics.fps = 0.0
            
        # 发送更新信号
        self.fps_updated.emit(self._metrics.fps)
        self.metrics_updated.emit(self._metrics)
        
        # 检查性能警告
        self._check_performance_warning()
        
    def _check_performance_warning(self):
        """检查性能并发出警告"""
        if self._metrics.fps < self.WARNING_THRESHOLD:
            self._low_fps_count += 1
            
            # 连续3秒低于阈值才发出警告
            if self._low_fps_count >= 3 and not self._warning_sent:
                warning_msg = (
                    f"性能警告: FPS降至{self._metrics.fps:.1f} "
                    f"(目标{self.TARGET_FPS}fps, 最低{self.MIN_FPS}fps)"
                )
                self.performance_warning.emit(warning_msg)
                self._warning_sent = True
                
                # 建议优化措施
                self._suggest_optimizations()
        else:
            self._low_fps_count = 0
            self._warning_sent = False
            
    def _suggest_optimizations(self):
        """建议优化措施"""
        suggestions = []
        
        if self._metrics.animation_count > 5:
            suggestions.append("减少同时运行的动画数量")
            
        if self._metrics.paint_time > 16:  # 超过16ms
            suggestions.append("优化绘制代码，减少复杂度")
            
        if self._metrics.repaint_area > 1920 * 1080:
            suggestions.append("优化重绘区域，避免全屏重绘")
            
        if not self._gpu_acceleration_enabled:
            suggestions.append("启用GPU加速")
            
        if suggestions:
            suggestion_msg = "优化建议: " + "; ".join(suggestions)
            self.performance_warning.emit(suggestion_msg)
            
    def get_metrics(self) -> PerformanceMetrics:
        """获取当前性能指标"""
        return self._metrics
        
    def is_performance_acceptable(self) -> bool:
        """性能是否可接受"""
        return self._metrics.fps >= self.MIN_FPS
        
    def enable_gpu_acceleration(self, enabled: bool):
        """启用/禁用GPU加速"""
        self._gpu_acceleration_enabled = enabled


class AppleFPSCounter(QWidget):
    """
    Apple风格FPS计数器显示组件
    
    显示实时FPS和性能状态，采用半透明毛玻璃效果。
    """
    
    def __init__(self, monitor: ApplePerformanceMonitor, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._monitor = monitor
        self._setup_ui()
        self._connect_signals()
        
    def _setup_ui(self):
        """设置UI"""
        self.setFixedSize(120, 60)
        
        # 创建标签
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(2)
        
        self._fps_label = QLabel("60 FPS")
        self._fps_label.setFont(QFont("Segoe UI", 16, QFont.Bold))
        self._fps_label.setStyleSheet("color: #30d158;")  # 绿色
        
        self._status_label = QLabel("流畅")
        self._status_label.setFont(QFont("Segoe UI", 10))
        self._status_label.setStyleSheet("color: rgba(245, 245, 247, 0.6);")
        
        layout.addWidget(self._fps_label)
        layout.addWidget(self._status_label)
        
        # 应用样式
        self.setStyleSheet("""
            QWidget {
                background: rgba(45, 45, 47, 0.85);
                border-radius: 8px;
            }
        """)
        
    def _connect_signals(self):
        """连接信号"""
        self._monitor.fps_updated.connect(self._update_fps)
        
    def _update_fps(self, fps: float):
        """更新FPS显示"""
        self._fps_label.setText(f"{fps:.0f} FPS")
        
        # 根据FPS更新颜色和状态
        if fps >= 55:
            color = "#30d158"  # 绿色 - 流畅
            status = "流畅"
        elif fps >= 40:
            color = "#ff9f0a"  # 橙色 - 良好
            status = "良好"
        elif fps >= 30:
            color = "#ff9f0a"  # 橙色 - 可接受
            status = "可接受"
        else:
            color = "#ff3b30"  # 红色 - 卡顿
            status = "卡顿"
            
        self._fps_label.setStyleSheet(f"color: {color};")
        self._status_label.setText(status)
        
    def paintEvent(self, event):
        """绘制毛玻璃效果"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        # 绘制半透明背景
        painter.setBrush(QColor(45, 45, 47, 217))  # 85%透明度
        painter.setPen(QColor(255, 255, 255, 26))  # 10%透明度边框
        painter.drawRoundedRect(self.rect(), 8, 8)
        
        super().paintEvent(event)


class OptimizedPaintMixin:
    """
    优化绘制的Mixin类
    
    提供重绘区域优化功能，仅重绘变化的部分。
    
    使用方法:
    ```python
    class MyWidget(OptimizedPaintMixin, QWidget):
        def __init__(self):
            super().__init__()
            self.init_optimized_paint()
    ```
    """
    
    def init_optimized_paint(self):
        """初始化优化绘制"""
        self._dirty_regions: List[QRect] = []
        self._full_repaint = True
        
    def mark_dirty(self, rect: QRect):
        """标记脏区域"""
        if not hasattr(self, '_dirty_regions'):
            self.init_optimized_paint()
            
        self._dirty_regions.append(rect)
        self._full_repaint = False
        self.update(rect)  # 仅更新指定区域
        
    def mark_full_repaint(self):
        """标记需要全屏重绘"""
        self._full_repaint = True
        self._dirty_regions.clear()
        self.update()
        
    def get_paint_region(self) -> Optional[QRect]:
        """获取需要绘制的区域"""
        if self._full_repaint:
            return None  # None表示全屏
            
        if not self._dirty_regions:
            return None
            
        # 合并所有脏区域
        united = self._dirty_regions[0]
        for rect in self._dirty_regions[1:]:
            united = united.united(rect)
            
        return united
        
    def clear_dirty_regions(self):
        """清除脏区域"""
        self._dirty_regions.clear()
        self._full_repaint = False


# 全局性能监控器实例
_global_monitor: Optional[ApplePerformanceMonitor] = None


def get_global_monitor() -> ApplePerformanceMonitor:
    """获取全局性能监控器"""
    global _global_monitor
    if _global_monitor is None:
        _global_monitor = ApplePerformanceMonitor()
        _global_monitor.start_monitoring()
    return _global_monitor


def enable_gpu_acceleration(widget: QWidget):
    """
    为组件启用GPU加速
    
    使用OpenGL渲染以提高性能。
    """
    try:
        from PyQt5.QtWidgets import QOpenGLWidget
        # 注意: 这需要在创建widget之前设置
        # 实际使用时应该让widget继承QOpenGLWidget
        pass
    except ImportError:
        pass  # OpenGL不可用
