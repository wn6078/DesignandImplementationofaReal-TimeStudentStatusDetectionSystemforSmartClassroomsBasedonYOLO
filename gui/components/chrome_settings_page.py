# -*- coding: utf-8 -*-
"""
Chrome风格系统设置页面

布局: 两列布局或居中单列，分组卡片形式呈现设置项
类似Chrome浏览器的设置页
"""

from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QComboBox, QSpinBox, QDoubleSpinBox,
                             QCheckBox, QFrame, QScrollArea, QSizePolicy,
                             QGridLayout)
from PyQt5.QtCore import pyqtSignal, Qt
from PyQt5.QtGui import QFont

class ChromeSettingsPage(QWidget):
    """Chrome风格系统设置页面
    
    Signals:
        settings_changed(dict): 配置更改时触发
    """
    
    settings_changed = pyqtSignal(dict)
    
    def __init__(self, current_config, parent=None):
        super().__init__(parent)
        self._current_config = current_config
        self._init_ui()
        self._load_config()
    
    def _init_ui(self):
        # 使用 QScrollArea 实现可滚动
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        
        container = QWidget()
        main_layout = QVBoxLayout(container)
        main_layout.setContentsMargins(40, 20, 40, 40) # 两侧留白，类似Chrome设置页居中
        main_layout.setSpacing(24)
        main_layout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        
        # 为了居中，我们可以在最外层套一个带Stretch的横向Layout
        center_widget = QWidget()
        center_layout = QVBoxLayout(center_widget)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(24)
        center_widget.setMaximumWidth(800) # 限制最大宽度
        
        # 页面标题
        page_title = QLabel("系统设置")
        page_title.setStyleSheet("QLabel { font-size: 24px; font-weight: bold; color: #202124; padding-bottom: 10px; }")
        center_layout.addWidget(page_title)
        
        # ========== 检测参数设置 ==========
        det_group = self._create_group("检测参数")
        det_grid = QGridLayout()
        det_grid.setSpacing(16)
        
        det_grid.addWidget(self._create_label("检测置信度阈值"), 0, 0)
        self._conf_spin = QDoubleSpinBox()
        self._conf_spin.setRange(0.1, 1.0)
        self._conf_spin.setSingleStep(0.05)
        self._conf_spin.setDecimals(2)
        det_grid.addWidget(self._conf_spin, 0, 1)
        
        det_grid.addWidget(self._create_label("NMS IOU阈值"), 1, 0)
        self._iou_spin = QDoubleSpinBox()
        self._iou_spin.setRange(0.1, 1.0)
        self._iou_spin.setSingleStep(0.05)
        self._iou_spin.setDecimals(2)
        det_grid.addWidget(self._iou_spin, 1, 1)
        
        det_grid.addWidget(self._create_label("推理设备"), 2, 0)
        self._device_combo = QComboBox()
        self._device_combo.addItems(["cpu", "0", "1"])
        det_grid.addWidget(self._device_combo, 2, 1)
        
        det_grid.setColumnStretch(0, 1)
        det_grid.setColumnStretch(1, 2)
        det_group.layout().addLayout(det_grid)
        center_layout.addWidget(det_group)
        
        # ========== 告警规则设置 ==========
        alert_group = self._create_group("告警规则")
        alert_grid = QGridLayout()
        alert_grid.setSpacing(16)
        
        alert_grid.addWidget(self._create_label("专注率过低阈值"), 0, 0)
        self._attention_spin = QDoubleSpinBox()
        self._attention_spin.setRange(0.0, 1.0)
        self._attention_spin.setSingleStep(0.05)
        self._attention_spin.setDecimals(2)
        alert_grid.addWidget(self._attention_spin, 0, 1)
        
        alert_grid.addWidget(self._create_label("人数异常下限"), 1, 0)
        self._min_students_spin = QSpinBox()
        self._min_students_spin.setRange(0, 100)
        alert_grid.addWidget(self._min_students_spin, 1, 1)
        
        self._cb_alert_phone = QCheckBox("玩手机行为告警")
        alert_grid.addWidget(self._cb_alert_phone, 2, 0, 1, 2)
        
        self._cb_alert_sleep = QCheckBox("睡觉/趴桌行为告警")
        alert_grid.addWidget(self._cb_alert_sleep, 3, 0, 1, 2)
        
        alert_grid.setColumnStretch(0, 1)
        alert_grid.setColumnStretch(1, 2)
        alert_group.layout().addLayout(alert_grid)
        center_layout.addWidget(alert_group)
        
        # ========== 系统性能设置 ==========
        perf_group = self._create_group("系统性能")
        perf_grid = QGridLayout()
        perf_grid.setSpacing(16)
        
        perf_grid.addWidget(self._create_label("数据统计更新间隔 (秒)"), 0, 0)
        self._update_interval_spin = QSpinBox()
        self._update_interval_spin.setRange(2, 300)
        perf_grid.addWidget(self._update_interval_spin, 0, 1)
        
        perf_grid.setColumnStretch(0, 1)
        perf_grid.setColumnStretch(1, 2)
        perf_group.layout().addLayout(perf_grid)
        center_layout.addWidget(perf_group)
        
        # ========== 界面显示设置 ==========
        ui_group = self._create_group("界面显示")
        ui_grid = QGridLayout()
        ui_grid.setSpacing(16)
        
        self._cb_show_boxes = QCheckBox("显示检测框")
        ui_grid.addWidget(self._cb_show_boxes, 0, 0, 1, 2)
        
        self._cb_show_labels = QCheckBox("显示标签文本")
        ui_grid.addWidget(self._cb_show_labels, 1, 0, 1, 2)
        
        self._cb_show_scores = QCheckBox("显示置信度分数")
        ui_grid.addWidget(self._cb_show_scores, 2, 0, 1, 2)
        
        ui_group.layout().addLayout(ui_grid)
        center_layout.addWidget(ui_group)
        
        # 保存与取消按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        self._btn_reset = QPushButton("恢复默认")
        self._btn_reset.setCursor(Qt.PointingHandCursor)
        self._btn_reset.clicked.connect(self._on_reset)
        btn_layout.addWidget(self._btn_reset)
        
        self._btn_save = QPushButton("保存设置")
        self._btn_save.setProperty("cssClass", "primary")
        self._btn_save.setCursor(Qt.PointingHandCursor)
        self._btn_save.clicked.connect(self._on_save)
        btn_layout.addWidget(self._btn_save)
        
        center_layout.addLayout(btn_layout)
        center_layout.addStretch()
        
        main_layout.addWidget(center_widget)
        scroll.setWidget(container)
        
        # 最外层
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(scroll)
        
    def _create_group(self, title: str) -> QFrame:
        """创建设置分组卡片"""
        group = QFrame()
        group.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-radius: 8px;
            }
        """)
        
        layout = QVBoxLayout(group)
        layout.setContentsMargins(24, 20, 24, 24)
        layout.setSpacing(16)
        
        title_lbl = QLabel(title)
        title_lbl.setStyleSheet("QLabel { font-size: 16px; font-weight: bold; color: #1a73e8; border: none; }")
        layout.addWidget(title_lbl)
        
        # 分隔线
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("QFrame { background-color: #e0e0e0; max-height: 1px; border: none; }")
        layout.addWidget(line)
        
        return group
        
    def _create_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet("QLabel { font-size: 14px; color: #202124; border: none; }")
        return lbl

    def _load_config(self):
        """加载当前配置到界面"""
        cfg = self._current_config.config if hasattr(self._current_config, 'config') else self._current_config
        # 检测参数
        det_cfg = cfg.get('detection', {})
        self._conf_spin.setValue(det_cfg.get('confidence_threshold', 0.25))
        self._iou_spin.setValue(det_cfg.get('nms_threshold', 0.45))
        index = self._device_combo.findText(det_cfg.get('device', 'cpu'))
        if index >= 0:
            self._device_combo.setCurrentIndex(index)
            
        # 告警规则
        alert_cfg = cfg.get('alert', {})
        rules_cfg = alert_cfg.get('rules', [])
        
        # 为了兼容，假设有一些默认逻辑。这里做简化映射。
        self._attention_spin.setValue(0.5)
        self._min_students_spin.setValue(10)
        self._cb_alert_phone.setChecked(True)
        self._cb_alert_sleep.setChecked(True)
        
        # 性能设置
        gui_cfg = cfg.get('gui', {})
        self._update_interval_spin.setValue(gui_cfg.get('history_update_interval', 10))
        
        # 界面显示
        ui_cfg = cfg.get('ui', {})
        self._cb_show_boxes.setChecked(ui_cfg.get('show_bounding_boxes', True))
        self._cb_show_labels.setChecked(ui_cfg.get('show_labels', True))
        self._cb_show_scores.setChecked(ui_cfg.get('show_conf_scores', True))

    def _on_save(self):
        """保存设置"""
        # 收集新配置
        new_settings = {
            "model": {
                "conf_threshold": self._conf_spin.value(),
                "iou_threshold": self._iou_spin.value(),
                "device": self._device_combo.currentText(),
            },
            "alert": {
                "thresholds": {
                    "attention_rate_low": self._attention_spin.value(),
                    "student_count_abnormal": self._min_students_spin.value(),
                },
                "enable_rules": []
            },
            "ui": {
                "show_bounding_boxes": self._cb_show_boxes.isChecked(),
                "show_labels": self._cb_show_labels.isChecked(),
                "show_conf_scores": self._cb_show_scores.isChecked(),
            },
            "gui": {
                "history_update_interval": self._update_interval_spin.value()
            }
        }
        
        if self._cb_alert_phone.isChecked():
            new_settings["alert"]["enable_rules"].append("playing_phone")
        if self._cb_alert_sleep.isChecked():
            new_settings["alert"]["enable_rules"].append("sleeping")
            
        # 其他默认规则如果本来存在，这里为了简化，假设外部会合并处理，或者在这里一并传递
        # 为了保险，我们发送增量更新信号或由外部控制器完整更新
        self.settings_changed.emit(new_settings)

    def _on_reset(self):
        """恢复默认设置界面表现（需点击保存才生效）"""
        self._conf_spin.setValue(0.25)
        self._iou_spin.setValue(0.45)
        self._device_combo.setCurrentIndex(0) # cpu
        self._attention_spin.setValue(0.5)
        self._min_students_spin.setValue(10)
        self._cb_alert_phone.setChecked(True)
        self._cb_alert_sleep.setChecked(True)
        self._update_interval_spin.setValue(10)
        self._cb_show_boxes.setChecked(True)
        self._cb_show_labels.setChecked(True)
        self._cb_show_scores.setChecked(True)
