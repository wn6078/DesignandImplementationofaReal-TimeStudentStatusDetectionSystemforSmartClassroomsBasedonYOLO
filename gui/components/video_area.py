"""
VideoArea组件 - 视频显示区域

支持自适应缩放，视频帧保持宽高比。
集成内存管理器以优化QPixmap内存使用。
增强功能：异常行为视觉提示、显示模式切换、截图功能

Apple风格增强（需求 6.1, 6.2, 6.10, 8.1-8.10）:
- 16px圆角设计
- 60-70%视频区域占比
- 2px线宽检测框，柔和颜色
- 毛玻璃标签（8px圆角，12px字号）
- 红色边框脉冲动画（2秒周期）
- 全屏模式（F键快捷键）
- 状态栏（FPS、分辨率、连接状态）
"""
import numpy as np
from enum import Enum
from PyQt5.QtWidgets import (QFrame, QVBoxLayout, QHBoxLayout, QLabel, 
                             QSizePolicy, QPushButton, QFileDialog, QMessageBox, QWidget)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QPoint, QRect, QPropertyAnimation, QEasingCurve, pyqtProperty
from PyQt5.QtGui import (QImage, QPixmap, QResizeEvent, QPainter, QPen, QColor, 
                         QFont, QPainterPath, QBrush, QLinearGradient)
from typing import Optional, List, Dict, Any
from datetime import datetime

# 导入内存管理器
try:
    from core.memory_manager import MemoryManager
except ImportError:
    MemoryManager = None

# 导入Apple主题和动画
try:
    from gui.themes.apple_theme_manager import AppleThemeManager, AppleDarkTheme, AppleLightTheme
    from gui.utils.apple_animations import AppleAnimation, AppleAnimationUtils
except ImportError:
    AppleThemeManager = None
    AppleDarkTheme = None
    AppleLightTheme = None
    AppleAnimation = None
    AppleAnimationUtils = None


class DisplayMode(Enum):
    """显示模式枚举"""
    FIT_WINDOW = "fit"          # 适应窗口（默认）
    ORIGINAL_SIZE = "original"  # 原始尺寸
    FULLSCREEN = "fullscreen"   # 全屏


class Detection:
    """检测结果数据类"""
    def __init__(self, bbox: QRect, student_id: str, behavior: str, confidence: float = 1.0):
        self.bbox = bbox  # 边界框
        self.student_id = student_id  # 学生ID
        self.behavior = behavior  # 行为状态
        self.confidence = confidence  # 置信度


class VideoArea(QFrame):
    """视频显示区域 - 支持自适应缩放和内存管理
    
    增强功能：
    - 异常行为视觉提示（边框闪烁）
    - 显示模式切换
    - 截图功能
    - 优化内存管理
    
    Apple风格增强（需求 6.1, 6.2, 6.10, 8.1-8.10）:
    - 16px圆角设计
    - 2px线宽检测框，柔和颜色
    - 毛玻璃标签（8px圆角，12px字号）
    - 红色边框脉冲动画（2秒周期）
    - 全屏模式（F键快捷键）
    - 状态栏（FPS、分辨率、连接状态）
    """
    
    # 信号
    screenshot_saved = pyqtSignal(str)  # 截图保存成功信号，参数为文件路径
    fullscreen_requested = pyqtSignal()  # 全屏请求信号
    frame_clicked = pyqtSignal(QPoint)  # 视频帧点击信号
    
    def __init__(self, memory_manager: Optional[MemoryManager] = None):
        super().__init__()
        self.setObjectName("card")
        self._current_pixmap = None  # 保存当前的原始pixmap用于缩放
        self._current_frame = None  # 当前视频帧（numpy数组）
        self._current_frame_key = None  # 当前帧的缓存键
        self._detections = []  # 检测结果列表
        self.memory_manager = memory_manager  # 内存管理器
        self.frame_counter = 0  # 帧计数器
        self._display_mode = DisplayMode.FIT_WINDOW  # 显示模式
        self._alert_active = False  # 异常告警是否激活
        self._alert_timer = None  # 告警闪烁定时器
        self._alert_opacity = 1.0  # 告警边框透明度（用于脉冲动画）
        
        # FPS统计
        self._fps = 0.0
        self._frame_times = []
        self._last_frame_time = None
        
        # 视频分辨率
        self._video_width = 0
        self._video_height = 0
        
        # 连接状态
        self._is_connected = False
        
        # Apple主题
        self._theme = AppleDarkTheme if AppleThemeManager is None else AppleThemeManager.get_current_theme()
        
        self._init_ui()
        self._setup_shortcuts()
    
    @pyqtProperty(float)
    def alertOpacity(self):
        """告警边框透明度属性（用于动画）"""
        return self._alert_opacity
    
    @alertOpacity.setter
    def alertOpacity(self, value):
        """设置告警边框透明度"""
        self._alert_opacity = value
        self.update()  # 触发重绘
    
    def _setup_shortcuts(self):
        """设置快捷键（需求 8.7）"""
        from PyQt5.QtWidgets import QShortcut
        from PyQt5.QtGui import QKeySequence
        
        # F键切换全屏
        fullscreen_shortcut = QShortcut(QKeySequence(Qt.Key_F), self)
        fullscreen_shortcut.activated.connect(self.toggle_fullscreen)
    
    def _init_ui(self):
        """初始化界面（Apple风格）"""
        # 设置尺寸策略为扩展，允许组件随窗口缩放
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        
        # 设置Apple风格样式（16px圆角，需求 8.1）
        self.setStyleSheet(f"""
            QFrame#card {{
                background-color: {self._theme.CARD_BG};
                border-radius: 16px;
                border: none;
            }}
        """)
        
        # 主布局
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)  # Apple标准间距
        main_layout.setSpacing(12)
        
        # 状态栏（需求 8.8, 8.9）
        self._create_status_bar(main_layout)
        
        # 视频显示容器（使用自定义绘制）
        self.video_display = QWidget()
        self.video_display.setObjectName("videoDisplay")
        self.video_display.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.video_display.setMinimumSize(640, 480)
        
        # 设置鼠标追踪以支持点击事件
        self.video_display.setMouseTracking(True)
        self.video_display.mousePressEvent = self._on_video_clicked
        
        # 重写paintEvent以自定义绘制
        self.video_display.paintEvent = self._paint_video
        
        main_layout.addWidget(self.video_display, 1)
        
        # 初始化告警脉冲动画定时器（需求 8.3）
        self._alert_timer = QTimer(self)
        self._alert_timer.timeout.connect(self._pulse_alert_border)
        
        # 显示占位提示
        self.show_placeholder()
    
    def _create_status_bar(self, parent_layout):
        """创建状态栏（需求 8.8, 8.9）"""
        status_bar = QHBoxLayout()
        status_bar.setSpacing(16)
        
        # 连接状态指示器
        self.status_indicator = QLabel()
        self.status_indicator.setFixedSize(12, 12)
        self._update_status_indicator(False)
        status_bar.addWidget(self.status_indicator)
        
        self.status_text = QLabel("未连接")
        self.status_text.setStyleSheet(f"""
            QLabel {{
                color: {self._theme.TEXT_SECONDARY};
                font-size: 12px;
            }}
        """)
        status_bar.addWidget(self.status_text)
        
        status_bar.addSpacing(16)
        
        # FPS显示
        self.fps_label = QLabel("0 fps")
        self.fps_label.setStyleSheet(f"""
            QLabel {{
                color: {self._theme.TEXT_SECONDARY};
                font-size: 12px;
            }}
        """)
        status_bar.addWidget(self.fps_label)
        
        # 分辨率显示
        self.resolution_label = QLabel("0x0")
        self.resolution_label.setStyleSheet(f"""
            QLabel {{
                color: {self._theme.TEXT_SECONDARY};
                font-size: 12px;
            }}
        """)
        status_bar.addWidget(self.resolution_label)
        
        status_bar.addStretch()
        
        # 全屏按钮
        self.fullscreen_button = QPushButton("⛶")
        self.fullscreen_button.setToolTip("全屏 (F)")
        self.fullscreen_button.setFixedSize(32, 32)
        self.fullscreen_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {self._theme.ACCENT};
                border: none;
                border-radius: 8px;
                color: #ffffff;
                font-size: 16px;
            }}
            QPushButton:hover {{
                background-color: {self._theme.ACCENT_HOVER};
            }}
            QPushButton:pressed {{
                background-color: {self._theme.ACCENT};
            }}
        """)
        self.fullscreen_button.clicked.connect(self.toggle_fullscreen)
        status_bar.addWidget(self.fullscreen_button)
        
        # 截图按钮
        self.screenshot_button = QPushButton("📷")
        self.screenshot_button.setToolTip("截图")
        self.screenshot_button.setFixedSize(32, 32)
        self.screenshot_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {self._theme.ACCENT};
                border: none;
                border-radius: 8px;
                color: #ffffff;
                font-size: 16px;
            }}
            QPushButton:hover {{
                background-color: {self._theme.ACCENT_HOVER};
            }}
            QPushButton:pressed {{
                background-color: {self._theme.ACCENT};
            }}
        """)
        self.screenshot_button.clicked.connect(self.take_screenshot)
        status_bar.addWidget(self.screenshot_button)
        
        parent_layout.addLayout(status_bar)
    
    def _update_status_indicator(self, connected: bool):
        """更新连接状态指示器"""
        color = self._theme.SUCCESS if connected else self._theme.TEXT_TERTIARY
        self.status_indicator.setStyleSheet(f"""
            QLabel {{
                background-color: {color};
                border-radius: 6px;
            }}
        """)
    
    def _on_video_clicked(self, event):
        """视频点击事件处理"""
        self.frame_clicked.emit(event.pos())
    
    def toggle_fullscreen(self):
        """切换全屏模式（需求 8.7）"""
        self.fullscreen_requested.emit()
    
    def _paint_video(self, event):
        """自定义绘制视频和检测框（需求 8.1-8.6）"""
        painter = QPainter(self.video_display)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        
        # 绘制背景（黑色，16px圆角）
        painter.fillRect(self.video_display.rect(), QColor("#000000"))
        
        # 绘制视频帧
        if self._current_pixmap is not None and not self._current_pixmap.isNull():
            # 计算缩放后的尺寸（保持宽高比）
            scaled_pixmap = self._current_pixmap.scaled(
                self.video_display.size(),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )
            
            # 居中绘制
            x = (self.video_display.width() - scaled_pixmap.width()) // 2
            y = (self.video_display.height() - scaled_pixmap.height()) // 2
            painter.drawPixmap(x, y, scaled_pixmap)
            
            # 绘制检测框和标签（需求 8.2, 8.4, 8.5, 8.6）
            if self._detections:
                # 计算缩放比例
                if self._video_width > 0 and self._video_height > 0:
                    scale_x = scaled_pixmap.width() / self._video_width
                    scale_y = scaled_pixmap.height() / self._video_height
                    
                    for detection in self._detections:
                        self._draw_detection(painter, detection, x, y, scale_x, scale_y)
        else:
            # 显示占位文字
            painter.setPen(QColor(self._theme.TEXT_SECONDARY))
            font = QFont("Segoe UI", 16)
            painter.setFont(font)
            painter.drawText(self.video_display.rect(), Qt.AlignCenter, "等待视频流...")
        
        # 绘制告警边框（需求 6.10, 8.3）
        if self._alert_active:
            pen = QPen(QColor(self._theme.ERROR))
            pen.setWidth(4)
            painter.setPen(pen)
            painter.setOpacity(self._alert_opacity)
            painter.drawRoundedRect(self.video_display.rect().adjusted(2, 2, -2, -2), 16, 16)
            painter.setOpacity(1.0)
    
    def _draw_detection(self, painter: QPainter, detection: Detection, 
                       offset_x: int, offset_y: int, scale_x: float, scale_y: float):
        """绘制单个检测框（Apple风格，需求 8.2, 8.4, 8.5, 8.6）"""
        # 缩放边界框坐标
        bbox = QRect(
            int(detection.bbox.x() * scale_x + offset_x),
            int(detection.bbox.y() * scale_y + offset_y),
            int(detection.bbox.width() * scale_x),
            int(detection.bbox.height() * scale_y)
        )
        
        # 获取行为颜色（柔和颜色，需求 8.2）
        color = self._get_behavior_color(detection.behavior)
        
        # 绘制检测框（2px线宽，4px圆角，需求 8.2）
        pen = QPen(color)
        pen.setWidth(2)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(bbox, 4, 4)
        
        # 绘制毛玻璃标签（需求 8.4, 8.5, 8.6）
        self._draw_glass_label(painter, detection, bbox, color)
    
    def _draw_glass_label(self, painter: QPainter, detection: Detection, 
                         bbox: QRect, color: QColor):
        """绘制毛玻璃标签（需求 8.4, 8.5, 8.6）"""
        # 标签文字
        label_text = f"{detection.student_id}\n{detection.behavior}"
        
        # 计算标签尺寸
        font = QFont("Segoe UI", 12)  # 12px字号（需求 8.6）
        painter.setFont(font)
        metrics = painter.fontMetrics()
        
        lines = label_text.split('\n')
        text_width = max(metrics.horizontalAdvance(line) for line in lines)
        text_height = metrics.height() * len(lines)
        
        padding = 8
        label_width = text_width + padding * 2
        label_height = text_height + padding * 2
        
        # 标签位置（检测框左上角）
        label_x = bbox.x()
        label_y = bbox.y() - label_height - 4
        
        # 如果标签超出顶部，放在检测框内部
        if label_y < 0:
            label_y = bbox.y() + 4
        
        label_rect = QRect(label_x, label_y, label_width, label_height)
        
        # 绘制毛玻璃背景（半透明，8px圆角，需求 8.4, 8.5）
        painter.save()
        painter.setOpacity(0.85)
        
        # 使用渐变背景
        gradient = QLinearGradient(label_rect.topLeft(), label_rect.bottomLeft())
        bg_color = QColor(self._theme.CARD_BG)
        bg_color.setAlpha(220)
        gradient.setColorAt(0, bg_color)
        gradient.setColorAt(1, bg_color.darker(110))
        
        painter.setBrush(QBrush(gradient))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(label_rect, 8, 8)  # 8px圆角（需求 8.5）
        
        painter.restore()
        
        # 绘制文字
        painter.setPen(QColor("#ffffff"))
        y_offset = label_y + padding + metrics.ascent()
        for line in lines:
            painter.drawText(label_x + padding, y_offset, line)
            y_offset += metrics.height()
    
    def _get_behavior_color(self, behavior: str) -> QColor:
        """获取行为状态颜色（柔和颜色，需求 8.2）"""
        # 使用柔和的颜色（降低饱和度）
        color_map = {
            "专注": QColor("#4CAF50"),      # 绿色
            "走神": QColor("#FF9800"),      # 橙色
            "低头": QColor("#F44336"),      # 红色
            "看手机": QColor("#9C27B0"),    # 紫色
            "举手": QColor("#2196F3"),      # 蓝色
            "睡觉": QColor("#607D8B"),      # 灰蓝色
        }
        
        color = color_map.get(behavior, QColor(self._theme.ACCENT))
        # 降低饱和度使颜色更柔和
        h, s, v, a = color.getHsv()
        color.setHsv(h, int(s * 0.7), v, a)
        return color
    
    def _pulse_alert_border(self):
        """脉冲动画效果（需求 6.10, 8.3）"""
        # 使用QPropertyAnimation实现平滑的脉冲效果
        if not hasattr(self, '_pulse_animation') or self._pulse_animation is None:
            self._pulse_animation = QPropertyAnimation(self, b"alertOpacity")
            self._pulse_animation.setDuration(1000)  # 1秒一个周期
            self._pulse_animation.setStartValue(1.0)
            self._pulse_animation.setEndValue(0.3)
            self._pulse_animation.setEasingCurve(QEasingCurve.InOutSine)
            self._pulse_animation.setLoopCount(-1)  # 无限循环
        
        if not self._pulse_animation.state() == QPropertyAnimation.Running:
            self._pulse_animation.start()
    
    def resizeEvent(self, event: QResizeEvent):
        """窗口大小改变事件处理
        
        当组件大小改变时，重新缩放当前显示的视频帧以保持宽高比。
        
        Args:
            event: 窗口大小改变事件对象
        """
        super().resizeEvent(event)
        
        # 触发重绘
        if self.video_display:
            self.video_display.update()
    
    def update_frame(self, frame: np.ndarray, detections: List[Detection] = None):
        """更新视频帧和检测结果（需求 8.1）
        
        Args:
            frame: numpy数组格式的视频帧 (BGR格式)
            detections: 检测结果列表
        """
        if frame is None or frame.size == 0:
            self.show_placeholder()
            return
        
        try:
            # 更新FPS统计
            self._update_fps()
            
            # 更新视频分辨率
            h, w = frame.shape[:2]
            if self._video_width != w or self._video_height != h:
                self._video_width = w
                self._video_height = h
                self.resolution_label.setText(f"{w}x{h}")
            
            # 清理前一帧的缓存
            if self._current_frame_key and self.memory_manager:
                self.memory_manager.clear_pixmap(self._current_frame_key)
            
            # 生成新的帧键
            self.frame_counter += 1
            frame_key = f"video_display_frame_{self.frame_counter}"
            self._current_frame_key = frame_key
            
            # 保存当前帧
            self._current_frame = frame
            
            # 更新检测结果
            if detections is not None:
                self._detections = detections
            
            if self.memory_manager:
                # 使用内存管理器创建QPixmap
                self._current_pixmap = self.memory_manager.create_pixmap(frame, frame_key)
            else:
                # 传统方式创建QPixmap
                # 转换BGR到RGB
                rgb_frame = frame[:, :, ::-1].copy()
                
                # 获取帧尺寸
                h, w, ch = rgb_frame.shape
                bytes_per_line = ch * w
                
                # 创建QImage
                q_image = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
                
                # 创建QPixmap
                self._current_pixmap = QPixmap.fromImage(q_image)
            
            # 触发重绘
            self.video_display.update()
            
        except Exception as e:
            print(f"设置视频帧失败: {e}")
            self.show_placeholder()
    
    def _update_fps(self):
        """更新FPS统计"""
        import time
        current_time = time.time()
        
        if self._last_frame_time is not None:
            frame_time = current_time - self._last_frame_time
            self._frame_times.append(frame_time)
            
            # 保留最近30帧的时间
            if len(self._frame_times) > 30:
                self._frame_times.pop(0)
            
            # 计算平均FPS
            if self._frame_times:
                avg_frame_time = sum(self._frame_times) / len(self._frame_times)
                self._fps = 1.0 / avg_frame_time if avg_frame_time > 0 else 0.0
                self.fps_label.setText(f"{self._fps:.1f} fps")
                
                # 如果FPS低于10，显示性能警告（需求 8.10）
                if self._fps < 10 and self._fps > 0:
                    self.fps_label.setStyleSheet(f"""
                        QLabel {{
                            color: {self._theme.WARNING};
                            font-size: 12px;
                            font-weight: bold;
                        }}
                    """)
                else:
                    self.fps_label.setStyleSheet(f"""
                        QLabel {{
                            color: {self._theme.TEXT_SECONDARY};
                            font-size: 12px;
                        }}
                    """)
        
        self._last_frame_time = current_time
    
    def set_frame(self, frame: np.ndarray):
        """设置视频帧（向后兼容方法）
        
        集成内存管理器以优化QPixmap内存使用
        需求 5.1: 确保QPixmap对象在适当时机显式释放内存
        需求 5.2: 视频帧处理完成后立即清理相关的图像对象
        
        Args:
            frame: numpy数组格式的视频帧 (BGR格式)
        """
        self.update_frame(frame, None)
    
    def set_connection_status(self, connected: bool):
        """设置连接状态指示器（需求 8.9）
        
        Args:
            connected: 是否已连接
        """
        self._is_connected = connected
        self._update_status_indicator(connected)
        
        if connected:
            self.status_text.setText("已连接")
            self.status_text.setStyleSheet(f"""
                QLabel {{
                    color: {self._theme.SUCCESS};
                    font-size: 12px;
                }}
            """)
        else:
            self.status_text.setText("未连接")
            self.status_text.setStyleSheet(f"""
                QLabel {{
                    color: {self._theme.TEXT_SECONDARY};
                    font-size: 12px;
                }}
            """)
    
    def show_placeholder(self):
        """显示占位提示
        
        需求 5.2: 清理相关的图像对象
        """
        # 清理当前帧缓存
        if self._current_frame_key and self.memory_manager:
            self.memory_manager.clear_pixmap(self._current_frame_key)
        
        self._current_pixmap = None
        self._current_frame = None
        self._current_frame_key = None
        self._detections = []
        
        # 触发重绘以显示占位文字
        if hasattr(self, 'video_display'):
            self.video_display.update()
    
    def set_detection_status(self, is_detecting: bool, has_results: bool = False):
        """设置检测状态指示器
        
        Args:
            is_detecting: 检测模块是否正在运行
            has_results: 是否有检测结果
        """
        self.detection_status_dot.setProperty("detecting", is_detecting)
        
        if is_detecting:
            if has_results:
                # 检测中且有结果 - 绿色
                self.detection_status_dot.setStyleSheet("""
                    QLabel {
                        background-color: #4caf50;
                        border-radius: 5px;
                    }
                """)
                self.detection_status_text.setText("检测中")
                self.detection_status_text.setStyleSheet("font-size: 12px; color: #4caf50;")
            else:
                # 检测中但无结果 - 黄色
                self.detection_status_dot.setStyleSheet("""
                    QLabel {
                        background-color: #ff9800;
                        border-radius: 5px;
                    }
                """)
                self.detection_status_text.setText("检测中(无目标)")
                self.detection_status_text.setStyleSheet("font-size: 12px; color: #ff9800;")
        else:
            # 未检测 - 灰色
            self.detection_status_dot.setStyleSheet("""
                QLabel {
                    background-color: #cccccc;
                    border-radius: 5px;
                }
            """)
            self.detection_status_text.setText("未检测")
            self.detection_status_text.setStyleSheet("font-size: 12px; color: #666666;")
    
    def get_detection_status(self) -> bool:
        """获取当前检测状态
        
        Returns:
            True如果正在检测，否则False
        """
        return self.detection_status_dot.property("detecting")
    
    def cleanup_memory(self):
        """清理内存资源
        
        需求 5.3: 切换视频文件时清理前一个视频的所有缓存数据
        """
        if self._current_frame_key and self.memory_manager:
            self.memory_manager.clear_pixmap(self._current_frame_key)
        
        self._current_pixmap = None
        self._current_frame_key = None
        self.frame_counter = 0
        
        # 清理显示
        self.video_display.clear()
    
    def set_memory_manager(self, memory_manager: MemoryManager):
        """设置内存管理器
        
        Args:
            memory_manager: 内存管理器实例
        """
        self.memory_manager = memory_manager

    def _update_video_display_style(self, alert_active: bool):
        """更新视频显示区域样式
        
        Args:
            alert_active: 是否激活告警边框
        """
        if alert_active:
            # 告警状态：红色边框
            self.video_display.setStyleSheet("""
                QLabel {
                    background-color: #000000;
                    border-radius: 8px;
                    border: 4px solid #f44336;
                }
            """)
        else:
            # 正常状态：无边框
            self.video_display.setStyleSheet("""
                QLabel {
                    background-color: #000000;
                    border-radius: 8px;
                }
            """)
    
    def _toggle_alert_border(self):
        """切换告警边框显示（用于闪烁效果）"""
        self._alert_active = not self._alert_active
        self._update_video_display_style(self._alert_active)
    
    def set_display_mode(self, mode: DisplayMode):
        """设置显示模式
        
        Args:
            mode: 显示模式枚举值
        """
        self._display_mode = mode
        # 重新缩放当前帧以应用新模式
        if self._current_pixmap is not None:
            self._update_scaled_pixmap()
    
    def get_display_mode(self) -> DisplayMode:
        """获取当前显示模式
        
        Returns:
            DisplayMode: 当前显示模式
        """
        return self._display_mode
    
    def take_screenshot(self):
        """截图功能 - 保存当前帧为图片"""
        if self._current_pixmap is None or self._current_pixmap.isNull():
            QMessageBox.warning(self, "截图失败", "当前没有可用的视频帧")
            return
        
        # 生成默认文件名（带时间戳）
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_filename = f"screenshot_{timestamp}.png"
        
        # 打开文件保存对话框
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "保存截图",
            default_filename,
            "PNG图片 (*.png);;JPEG图片 (*.jpg);;所有文件 (*.*)"
        )
        
        if filename:
            try:
                # 保存当前pixmap
                success = self._current_pixmap.save(filename)
                if success:
                    self.screenshot_saved.emit(filename)
                    QMessageBox.information(self, "截图成功", f"截图已保存到：\n{filename}")
                else:
                    QMessageBox.warning(self, "截图失败", "保存图片文件失败")
            except Exception as e:
                QMessageBox.critical(self, "截图错误", f"保存截图时发生错误：\n{str(e)}")
    
    def show_abnormal_behavior_alert(self, duration_ms: int = 3000):
        """显示异常行为视觉提示（边框闪烁）
        
        Args:
            duration_ms: 闪烁持续时间（毫秒），默认3秒
        """
        # 启动闪烁定时器（每500ms切换一次）
        if not self._alert_timer.isActive():
            self._alert_active = True
            self._update_video_display_style(True)
            self._alert_timer.start(500)
            
            # 设置停止定时器
            QTimer.singleShot(duration_ms, self.stop_abnormal_behavior_alert)
    
    def stop_abnormal_behavior_alert(self):
        """停止异常行为视觉提示"""
        if self._alert_timer.isActive():
            self._alert_timer.stop()
        self._alert_active = False
        self._update_video_display_style(False)
    
    def is_showing_placeholder(self) -> bool:
        """检查是否正在显示占位符
        
        Returns:
            bool: 如果正在显示占位符返回True
        """
        return self._current_pixmap is None

    # Updated methods for Apple style
    def set_detection_status_apple(self, is_detecting: bool, has_results: bool = False):
        """设置检测状态（Apple风格，向后兼容）
        
        Args:
            is_detecting: 检测模块是否正在运行
            has_results: 是否有检测结果
        """
        # 保留向后兼容性，但不再使用
        pass
    
    def get_detection_status_apple(self) -> bool:
        """获取当前检测状态（Apple风格）
        
        Returns:
            True如果有检测结果，否则False
        """
        return len(self._detections) > 0
    
    def cleanup_memory_apple(self):
        """清理内存资源（Apple风格）
        
        需求 5.3: 切换视频文件时清理前一个视频的所有缓存数据
        """
        if self._current_frame_key and self.memory_manager:
            self.memory_manager.clear_pixmap(self._current_frame_key)
        
        self._current_pixmap = None
        self._current_frame = None
        self._current_frame_key = None
        self._detections = []
        self.frame_counter = 0
        
        # 清理显示
        if hasattr(self, 'video_display'):
            self.video_display.update()
    
    def set_display_mode_apple(self, mode: DisplayMode):
        """设置显示模式（Apple风格）
        
        Args:
            mode: 显示模式枚举值
        """
        self._display_mode = mode
        # 触发重绘
        if hasattr(self, 'video_display'):
            self.video_display.update()
    
    def show_abnormal_behavior_alert_apple(self, duration_ms: int = 2000):
        """显示异常行为视觉提示（Apple风格脉冲动画，需求 6.10, 8.3）
        
        Args:
            duration_ms: 脉冲持续时间（毫秒），默认2秒
        """
        if not self._alert_active:
            self._alert_active = True
            self._pulse_alert_border()
            
            # 设置停止定时器
            QTimer.singleShot(duration_ms, self.stop_abnormal_behavior_alert_apple)
    
    def stop_abnormal_behavior_alert_apple(self):
        """停止异常行为视觉提示（Apple风格）"""
        self._alert_active = False
        if hasattr(self, '_pulse_animation') and self._pulse_animation:
            self._pulse_animation.stop()
        self._alert_opacity = 1.0
        if hasattr(self, 'video_display'):
            self.video_display.update()
