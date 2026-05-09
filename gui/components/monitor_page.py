"""
MonitorPage - 实时监控页

显示实时视频、关键指标、告警列表和控制按钮。
"""

import logging
import os
from typing import Optional
import numpy as np
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QPushButton, QListWidget, QFrame, QMessageBox,
                             QFileDialog, QComboBox)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont, QPixmap, QImage

from gui.components.page_base import PageBase
from gui.utils.video_manager import VideoManager
from gui.utils.simple_tracker import SimpleTracker
from core.detection import DetectionModule
from core.detection_result import DetectionResult
from core.behavior_state import BehaviorState
import cv2
from PIL import Image, ImageDraw, ImageFont

# 配置日志
logger = logging.getLogger(__name__)


class MonitorPage(PageBase):
    """实时监控页
    
    显示实时视频、关键指标、告警列表和控制按钮。
    支持三种布局模式的响应式调整。
    """
    
    # 信号
    start_clicked = pyqtSignal()
    stop_clicked = pyqtSignal()
    pause_clicked = pyqtSignal()
    source_changed = pyqtSignal(str, str)  # (source_type, source_path)
    
    def __init__(self, parent: Optional[QWidget] = None):
        """初始化实时监控页
        
        Args:
            parent: 父组件
        """
        super().__init__(parent)
        
        # 指标卡片
        self._student_card: Optional[MetricsCard] = None
        self._attention_card: Optional[MetricsCard] = None
        self._alert_card: Optional[MetricsCard] = None
        
        # 视频显示
        self._video_label: Optional[QLabel] = None
        
        # 告警列表
        self._alert_list: Optional[QListWidget] = None
        
        # 控制按钮
        self._start_button: Optional[QPushButton] = None
        self._stop_button: Optional[QPushButton] = None
        self._pause_button: Optional[QPushButton] = None
        
        # 视频源选择
        self._source_combo: Optional[QComboBox] = None
        self._file_button: Optional[QPushButton] = None
        
        # 视频管理器
        self._video_manager = VideoManager()
        self._video_manager.frame_ready.connect(self._process_frame)
        self._video_manager.error_occurred.connect(self._handle_video_error)
        
        # 检测模块
        self._detector: Optional[DetectionModule] = None
        self._detection_running = False
        self._initialize_detection_module()
        
        # 跟踪器
        self._tracker = SimpleTracker(iou_threshold=0.3, max_age=30)
        
        # 设置UI
        self._setup_ui()
        
        logger.info("MonitorPage初始化完成")
    
    def _setup_ui(self):
        """设置UI结构"""
        # 主布局
        self._main_layout = QVBoxLayout(self)
        self._main_layout.setContentsMargins(24, 24, 24, 24)
        self._main_layout.setSpacing(16)
        
        # 中部：视频和告警
        self._content_layout = QHBoxLayout()
        self._content_layout.setSpacing(16)
        
        # 视频显示区域
        self._video_frame = QFrame(self)
        self._video_frame.setFrameShape(QFrame.StyledPanel)
        self._video_frame.setStyleSheet("""
            QFrame {
                background-color: #2d2d2f;
                border-radius: 16px;
            }
        """)
        video_layout = QVBoxLayout(self._video_frame)
        
        self._video_label = QLabel("📹 视频显示区域 | 等待视频源...")
        self._video_label.setAlignment(Qt.AlignCenter)
        self._video_label.setMinimumSize(640, 480)
        self._video_label.setStyleSheet("color: #6366f1; font-size: 16px; font-weight: bold;")
        video_layout.addWidget(self._video_label)
        
        self._content_layout.addWidget(self._video_frame, 2)
        
        # 告警列表
        self._alert_frame = QFrame(self)
        self._alert_frame.setFrameShape(QFrame.StyledPanel)
        self._alert_frame.setStyleSheet("""
            QFrame {
                background-color: #2d2d2f;
                border-radius: 16px;
            }
        """)
        alert_layout = QVBoxLayout(self._alert_frame)
        
        alert_title = QLabel("🔔 实时告警 | 异常行为提示")
        alert_title.setStyleSheet("color: #f5f5f7; font-size: 16px; font-weight: bold;")
        alert_layout.addWidget(alert_title)
        
        self._alert_list = QListWidget(self)
        self._alert_list.setStyleSheet("""
            QListWidget {
                background-color: transparent;
                border: none;
                color: #f5f5f7;
            }
        """)
        alert_layout.addWidget(self._alert_list)
        
        self._content_layout.addWidget(self._alert_frame, 1)
        
        self._main_layout.addLayout(self._content_layout)
        
        # 底部：控制按钮
        self._control_layout = QHBoxLayout()
        self._control_layout.setSpacing(16)
        
        # 视频源选择
        source_label = QLabel("视频源:")
        source_label.setStyleSheet("color: #f5f5f7; font-size: 14px;")
        
        self._source_combo = QComboBox(self)
        self._source_combo.addItems(["摄像头", "视频文件"])
        self._source_combo.setFixedHeight(40)
        self._source_combo.setMinimumWidth(120)
        self._source_combo.setStyleSheet("""
            QComboBox {
                background-color: #3a3a3c;
                color: #f5f5f7;
                border: none;
                border-radius: 8px;
                padding: 0 10px;
                font-size: 14px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 5px solid #f5f5f7;
                margin-right: 10px;
            }
        """)
        self._source_combo.currentIndexChanged.connect(self._on_source_changed)
        
        self._file_button = QPushButton("选择文件")
        self._file_button.setFixedHeight(40)
        self._file_button.setMinimumWidth(100)
        self._file_button.setEnabled(False)
        self._file_button.setStyleSheet("""
            QPushButton {
                background-color: #3a3a3c;
                color: #f5f5f7;
                border: none;
                border-radius: 8px;
                font-size: 14px;
            }
            QPushButton:hover:enabled {
                background-color: #48484a;
            }
            QPushButton:disabled {
                background-color: #2d2d2f;
                color: #636366;
            }
        """)
        self._file_button.clicked.connect(self._select_video_file)
        
        self._start_button = QPushButton("开始")
        self._stop_button = QPushButton("停止")
        self._pause_button = QPushButton("暂停")
        
        for btn in [self._start_button, self._stop_button, self._pause_button]:
            btn.setFixedHeight(40)
            btn.setMinimumWidth(100)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #6366f1;
                    color: #ffffff;
                    border: none;
                    border-radius: 8px;
                    font-size: 14px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #8b5cf6;
                }
            """)
        
        self._start_button.clicked.connect(self._on_start_clicked)
        self._stop_button.clicked.connect(self._on_stop_clicked)
        self._pause_button.clicked.connect(self._on_pause_clicked)
        
        self._control_layout.addWidget(source_label)
        self._control_layout.addWidget(self._source_combo)
        self._control_layout.addWidget(self._file_button)
        self._control_layout.addStretch()
        self._control_layout.addWidget(self._start_button)
        self._control_layout.addWidget(self._stop_button)
        self._control_layout.addWidget(self._pause_button)
        self._control_layout.addStretch()
        
        self._main_layout.addLayout(self._control_layout)
        
        logger.debug("MonitorPage UI设置完成")
    
    def _initialize_detection_module(self):
        """初始化检测模块"""
        try:
            # 尝试加载检测模型
            model_path = "models/best.pt"  # 默认模型路径
            
            # 检查模型文件是否存在
            if not os.path.exists(model_path):
                logger.warning(f"检测模型文件不存在: {model_path}，检测功能将不可用")
                self._detector = None
                return
            
            # 初始化检测模块
            self._detector = DetectionModule(
                model_path=model_path,
                device='cpu',  # 使用CPU以确保兼容性
                enable_cache=False,  # 禁用缓存以确保每帧都进行实际检测
                enable_cpu_optimization=True
            )
            
            if self._detector.is_available:
                logger.info("检测模块初始化成功")
            else:
                error_msg = self._detector.error_message or "未知错误"
                logger.warning(f"检测模块初始化失败: {error_msg}")
                self._detector = None
                
        except Exception as e:
            logger.warning(f"初始化检测模块时出错: {str(e)}，将以仅视频模式运行")
            self._detector = None
    
    def _process_frame(self, frame):
        """处理视频帧（检测+跟踪+绘制）
        
        Args:
            frame: 视频帧（QImage）
        """
        try:
            # 如果检测模块不可用，直接显示原始帧
            if self._detector is None or not self._detection_running:
                self.update_video_frame(frame)
                return
            
            # 将QImage转换为numpy数组
            if isinstance(frame, QImage):
                width = frame.width()
                height = frame.height()
                ptr = frame.bits()
                ptr.setsize(frame.byteCount())
                
                # 根据图像格式确定通道数
                if frame.format() == QImage.Format_RGB888:
                    channels = 3
                    arr = np.array(ptr).reshape(height, width, channels)
                    frame_bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
                elif frame.format() in [QImage.Format_RGBA8888, QImage.Format_ARGB32]:
                    channels = 4
                    arr = np.array(ptr).reshape(height, width, channels)
                    frame_bgr = cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)
                else:
                    # 其他格式，尝试自动检测通道数
                    total_bytes = frame.byteCount()
                    expected_bytes = width * height
                    if total_bytes == expected_bytes * 3:
                        channels = 3
                        arr = np.array(ptr).reshape(height, width, channels)
                        frame_bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
                    elif total_bytes == expected_bytes * 4:
                        channels = 4
                        arr = np.array(ptr).reshape(height, width, channels)
                        frame_bgr = cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)
                    else:
                        raise ValueError(f"无法确定图像格式: {frame.format()}, 字节数: {total_bytes}")
            else:
                frame_bgr = frame
            
            # 执行检测
            detections = self._detector.detect(frame_bgr)
            
            # 使用跟踪器分配跟踪ID
            if detections:
                detections = self._tracker.update(detections)
                frame_bgr = self._draw_detections(frame_bgr, detections)
            
            # 转换回QImage并显示
            height, width, channel = frame_bgr.shape
            bytes_per_line = 3 * width
            frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            q_image = QImage(frame_rgb.data, width, height, bytes_per_line, QImage.Format_RGB888)
            
            self.update_video_frame(q_image)
            
        except Exception as e:
            logger.error(f"处理视频帧时出错: {str(e)}")
            # 出错时显示原始帧
            self.update_video_frame(frame)
    
    def _draw_detections(self, frame: np.ndarray, detections: list) -> np.ndarray:
        """在帧上绘制检测结果（使用 PIL 支持中文）"""
        # 定义行为状态对应的颜色（BGR格式）
        color_map = {
            'HAND_UP':      (0, 255, 0),      # 绿色 - 举手
            'READING':      (255, 255, 0),    # 青色 - 阅读
            'WRITING':      (0, 235, 255),    # 黄色 - 写作
            'USING_DEVICE': (255, 0, 255),    # 品红 - 使用手机
            'HEAD_DOWN':    (0, 165, 255),    # 橙色 - 低头
            'SLEEPING':     (128, 0, 128),    # 紫色 - 趴桌
        }

        # 加载中文字体
        font = self._load_pil_font(18)
        
        # 统计本帧的行为状态分布（用于调试）
        if not hasattr(self, '_frame_debug_count'):
            self._frame_debug_count = 0
        self._frame_debug_count += 1
        
        if self._frame_debug_count % 30 == 0 and detections:  # 每30帧输出一次
            state_counts = {}
            for det in detections:
                state_name = det.behavior_state.name
                state_counts[state_name] = state_counts.get(state_name, 0) + 1
            logger.warning(f"[GUI帧 {self._frame_debug_count}] 显示的行为状态分布: {state_counts}")

        for detection in detections:
            try:
                x1, y1, x2, y2 = map(int, detection.bbox)
                behavior_state = detection.behavior_state.name
                color_bgr = color_map.get(behavior_state, (255, 255, 255))
                
                # 调试：输出颜色映射
                if not hasattr(self, '_color_debug_count'):
                    self._color_debug_count = 0
                self._color_debug_count += 1
                if self._color_debug_count <= 5:  # 只输出前5个
                    logger.warning(f"[颜色调试] behavior_state.name='{behavior_state}', color={color_bgr}, 是否在map中={behavior_state in color_map}")

                # 绘制边界框
                cv2.rectangle(frame, (x1, y1), (x2, y2), color_bgr, 2)

                # 构建中文标签
                state_name = BehaviorState.get_name(detection.behavior_state.value)
                
                # 调试日志：输出每个检测框的行为状态
                if not hasattr(self, '_gui_debug_count'):
                    self._gui_debug_count = 0
                self._gui_debug_count += 1
                if self._gui_debug_count % 100 == 0:  # 每100个检测框输出一次
                    logger.warning(f"[GUI显示] 检测框 behavior_state={detection.behavior_state}, value={detection.behavior_state.value}, name={state_name}")
                
                track_id = getattr(detection, 'track_id', -1)
                if track_id >= 0:
                    label = f"ID:{track_id} {state_name} {detection.confidence:.2f}"
                else:
                    label = f"{state_name} {detection.confidence:.2f}"

                # 用 PIL 绘制中文
                frame = self._put_chinese_text(frame, label, (x1, max(y1 - 22, 0)),
                                               color_bgr, font)
            except Exception as e:
                logger.warning(f"绘制检测框时出错: {str(e)}")
                continue

        return frame

    def _load_pil_font(self, size: int = 18) -> ImageFont.FreeTypeFont:
        """加载中文字体"""
        candidates = [
            "C:/Windows/Fonts/msyh.ttc",
            "C:/Windows/Fonts/simhei.ttf",
            "C:/Windows/Fonts/simsun.ttc",
            "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        ]
        for path in candidates:
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
        return ImageFont.load_default()

    def _put_chinese_text(self, frame: np.ndarray, text: str,
                          pos, color_bgr, font) -> np.ndarray:
        """用 PIL 在 BGR 帧上绘制中文文字（带背景色）"""
        img_pil = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(img_pil)
        x, y = pos
        bbox = draw.textbbox((x, y), text, font=font)
        # 背景色（BGR→RGB）
        bg = (color_bgr[2], color_bgr[1], color_bgr[0])
        draw.rectangle(bbox, fill=bg)
        draw.text((x, y), text, font=font, fill=(255, 255, 255))
        return cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
    
    def apply_layout_mode(self, mode: str):
        """应用布局模式
        
        Args:
            mode: 布局模式 ("wide", "standard", "compact")
        """
        super().apply_layout_mode(mode)
        
        # 清除现有布局
        if self._content_layout:
            for i in reversed(range(self._content_layout.count())):
                item = self._content_layout.itemAt(i)
                if item.widget():
                    item.widget().setParent(None)
        
        if mode == "wide":
            # 宽屏模式：视频和告警并排
            self._content_layout.setDirection(QHBoxLayout.LeftToRight)
            self._content_layout.addWidget(self._video_frame, 2)
            self._content_layout.addWidget(self._alert_frame, 1)
            
        elif mode == "standard":
            # 标准模式：视频和告警垂直排列
            self._content_layout.setDirection(QVBoxLayout.TopToBottom)
            self._content_layout.addWidget(self._video_frame)
            self._content_layout.addWidget(self._alert_frame)
            
        else:  # compact
            # 紧凑模式：所有组件垂直排列
            self._content_layout.setDirection(QVBoxLayout.TopToBottom)
            self._content_layout.addWidget(self._video_frame)
            self._content_layout.addWidget(self._alert_frame)
        
        logger.info(f"MonitorPage布局模式已应用: {mode}")
    
    def update_metrics(self, students: int, attention: float, alerts: int):
        """更新指标数据
        
        注意：此方法保留用于向后兼容，但不再更新UI（指标卡片已移除）
        
        Args:
            students: 学生总数
            attention: 专注率（0-100）
            alerts: 今日告警数
        """
        # 指标卡片已移除，此方法保留用于向后兼容
        # 不执行任何操作
        logger.debug(f"update_metrics调用（已弃用）: 学生={students}, 专注率={attention}%, 告警={alerts}")
    
    def update_video_frame(self, frame):
        """更新视频帧
        
        Args:
            frame: 视频帧（numpy数组或QImage）
        """
        if isinstance(frame, QImage):
            pixmap = QPixmap.fromImage(frame)
            self._video_label.setPixmap(pixmap.scaled(
                self._video_label.size(), 
                Qt.KeepAspectRatio, 
                Qt.SmoothTransformation
            ))
        
        logger.debug("更新视频帧")
    
    def add_alert(self, alert_text: str):
        """添加告警
        
        Args:
            alert_text: 告警文本
        """
        self._alert_list.addItem(alert_text)
        
        # 限制告警列表长度
        if self._alert_list.count() > 50:
            self._alert_list.takeItem(0)
        
        # 滚动到最新告警
        self._alert_list.scrollToBottom()
        
        logger.debug(f"添加告警: {alert_text}")
    
    def clear_alerts(self):
        """清空告警列表"""
        self._alert_list.clear()
        logger.debug("清空告警列表")
    
    def on_page_activated(self):
        """页面激活"""
        super().on_page_activated()
        logger.info("MonitorPage已激活")
    
    def on_page_deactivated(self):
        """页面停用"""
        super().on_page_deactivated()
        
        # 停止视频播放
        if self._video_manager:
            self._video_manager.stop()
        
        # 停止检测
        if self._detection_running:
            self._detection_running = False
            logger.info("检测模块已停止（页面停用）")
        
        logger.info("MonitorPage已停用")
    
    def on_theme_changed(self, theme_name: str):
        """主题改变时调用
        
        Args:
            theme_name: 主题名称 ("dark", "light")
        """
        super().on_theme_changed(theme_name)
        logger.info(f"MonitorPage 主题已切换: {theme_name}")
        
        if theme_name == 'dark':
            self._apply_dark_theme()
        else:
            self._apply_light_theme()
    
    def _apply_dark_theme(self):
        """应用深色主题"""
        # 视频区域样式
        self._video_frame.setStyleSheet("""
            QFrame {
                background-color: #2d2d2f;
                border-radius: 16px;
            }
        """)
        
        # 告警面板样式
        self._alert_frame.setStyleSheet("""
            QFrame {
                background-color: #2d2d2f;
                border-radius: 16px;
            }
        """)
        
        # 告警列表样式
        self._alert_list.setStyleSheet("""
            QListWidget {
                background-color: transparent;
                border: none;
                color: #f5f5f7;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #48484a;
            }
            QListWidget::item:selected {
                background-color: #6366f1;
            }
        """)
        
        # 视频标签样式
        self._video_label.setStyleSheet("color: #6366f1; font-size: 16px; font-weight: bold;")
        
        # 按钮样式
        button_style = """
            QPushButton {
                background-color: #6366f1;
                color: #ffffff;
                border: none;
                border-radius: 8px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #8b5cf6;
            }
        """
        self._start_button.setStyleSheet(button_style)
        self._stop_button.setStyleSheet(button_style)
        self._pause_button.setStyleSheet(button_style)
        
        # 文件选择按钮样式
        self._file_button.setStyleSheet("""
            QPushButton {
                background-color: #3a3a3c;
                color: #f5f5f7;
                border: none;
                border-radius: 8px;
                font-size: 14px;
            }
            QPushButton:hover:enabled {
                background-color: #48484a;
            }
            QPushButton:disabled {
                background-color: #2d2d2f;
                color: #636366;
            }
        """)
        
        # 下拉框样式
        self._source_combo.setStyleSheet("""
            QComboBox {
                background-color: #3a3a3c;
                color: #f5f5f7;
                border: none;
                border-radius: 8px;
                padding: 0 10px;
                font-size: 14px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 5px solid #f5f5f7;
                margin-right: 10px;
            }
        """)
    
    def _apply_light_theme(self):
        """应用浅色主题"""
        # 视频区域样式
        self._video_frame.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border-radius: 16px;
            }
        """)
        
        # 告警面板样式
        self._alert_frame.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border-radius: 16px;
            }
        """)
        
        # 告警列表样式
        self._alert_list.setStyleSheet("""
            QListWidget {
                background-color: transparent;
                border: none;
                color: #1c1c1e;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #e5e5e7;
            }
            QListWidget::item:selected {
                background-color: #6366f1;
            }
        """)
        
        # 视频标签样式
        self._video_label.setStyleSheet("color: #6366f1; font-size: 16px; font-weight: bold;")
        
        # 按钮样式
        button_style = """
            QPushButton {
                background-color: #6366f1;
                color: #ffffff;
                border: none;
                border-radius: 8px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #8b5cf6;
            }
        """
        self._start_button.setStyleSheet(button_style)
        self._stop_button.setStyleSheet(button_style)
        self._pause_button.setStyleSheet(button_style)
        
        # 文件选择按钮样式
        self._file_button.setStyleSheet("""
            QPushButton {
                background-color: #e5e5e7;
                color: #1c1c1e;
                border: none;
                border-radius: 8px;
                font-size: 14px;
            }
            QPushButton:hover:enabled {
                background-color: #d1d1d6;
            }
            QPushButton:disabled {
                background-color: #f5f5f7;
                color: #a1a1a6;
            }
        """)
        
        # 下拉框样式
        self._source_combo.setStyleSheet("""
            QComboBox {
                background-color: #e5e5e7;
                color: #1c1c1e;
                border: none;
                border-radius: 8px;
                padding: 0 10px;
                font-size: 14px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 5px solid #1c1c1e;
                margin-right: 10px;
            }
        """)
    
    def _on_source_changed(self, index: int):
        """视频源选择改变
        
        Args:
            index: 选择的索引（0=摄像头，1=视频文件）
        """
        if index == 1:  # 视频文件
            self._file_button.setEnabled(True)
        else:  # 摄像头
            self._file_button.setEnabled(False)
            self.source_changed.emit('camera', '0')
        
        logger.debug(f"视频源切换: {'视频文件' if index == 1 else '摄像头'}")
    
    def _select_video_file(self):
        """选择视频文件"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择视频文件",
            "",
            "视频文件 (*.mp4 *.avi *.mov *.mkv);;所有文件 (*.*)"
        )
        
        if file_path:
            logger.info(f"选择视频文件: {file_path}")
            self.source_changed.emit('file', file_path)
    
    def _on_start_clicked(self):
        """开始按钮点击"""
        # 检查视频源
        source_index = self._source_combo.currentIndex()
        
        if source_index == 1:  # 视频文件，检查是否已选择
            # 通过检查是否有已记录的文件源来判断
            # 如果没有选择文件，提示用户
            # 注意：文件路径由主窗口通过 source_changed 信号管理
            pass
        
        # 重置跟踪器
        self._tracker.reset()
        
        self.start_clicked.emit()
        logger.info("开始播放视频")
    
    def _on_stop_clicked(self):
        """停止按钮点击"""
        # 停止检测
        if self._detection_running:
            self._detection_running = False
            logger.info("检测模块已停止")
        
        # 重置跟踪器
        self._tracker.reset()
        
        # 清空视频显示
        self._video_label.clear()
        self._video_label.setText("视频显示区域")
        self.stop_clicked.emit()
        logger.info("停止播放视频")
    
    def _on_pause_clicked(self):
        """暂停按钮点击"""
        # 切换暂停按钮文本
        if self._pause_button.text() == "暂停":
            self._pause_button.setText("继续")
            logger.info("暂停播放视频")
        else:
            self._pause_button.setText("暂停")
            logger.info("恢复播放视频")
        
        self.pause_clicked.emit()
    
    def _handle_video_error(self, error_msg: str):
        """处理视频错误
        
        Args:
            error_msg: 错误消息
        """
        logger.error(f"视频错误: {error_msg}")
        
        # 显示错误提示
        QMessageBox.warning(
            self,
            "视频错误",
            error_msg
        )
        
        # 重置暂停按钮文本
        self._pause_button.setText("暂停")
    
    def toggle_fullscreen(self):
        """切换全屏模式
        
        全屏时隐藏告警面板和控制栏，视频区域撑满；退出全屏时恢复。
        需求 7.1
        """
        self._is_fullscreen = not getattr(self, '_is_fullscreen', False)
        if self._is_fullscreen:
            # 隐藏告警面板和控制栏各控件
            self._alert_frame.hide()
            for widget in [self._source_combo, self._file_button,
                           self._start_button, self._stop_button, self._pause_button]:
                if widget:
                    widget.hide()
        else:
            # 恢复显示
            self._alert_frame.show()
            for widget in [self._source_combo, self._file_button,
                           self._start_button, self._stop_button, self._pause_button]:
                if widget:
                    widget.show()

    def __del__(self):
        """析构函数：确保资源被释放"""
        try:
            if hasattr(self, '_video_manager') and self._video_manager:
                self._video_manager.release()
        except RuntimeError:
            # Qt对象可能已被删除，忽略错误
            pass
