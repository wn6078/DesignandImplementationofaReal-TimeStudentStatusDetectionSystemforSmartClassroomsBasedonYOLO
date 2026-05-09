"""
设置对话框组件

提供用户偏好设置界面，包括界面、性能、数据、告警等分类设置。
"""

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget,
    QLabel, QComboBox, QCheckBox, QSpinBox, QDoubleSpinBox,
    QPushButton, QGroupBox, QFormLayout, QMessageBox, QSlider
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont
import logging
from pathlib import Path
from typing import Optional

from models.ui_config import UIConfig

logger = logging.getLogger(__name__)


class SettingsDialog(QDialog):
    """
    设置对话框
    
    提供分类标签页界面，允许用户自定义系统设置。
    
    Signals:
        settings_applied: 设置应用信号，参数为UIConfig对象
        settings_saved: 设置保存信号
    """
    
    settings_applied = pyqtSignal(UIConfig)
    settings_saved = pyqtSignal()
    
    def __init__(self, config: Optional[UIConfig] = None, parent=None):
        """
        初始化设置对话框
        
        Args:
            config: 当前配置对象，如果为None则使用默认配置
            parent: 父窗口
        """
        super().__init__(parent)
        
        self.config = config if config else UIConfig()
        self.original_config = UIConfig.from_dict(self.config.to_dict())  # 保存原始配置
        
        self.setWindowTitle("系统设置")
        self.setMinimumSize(600, 500)
        self.setModal(True)
        
        self._init_ui()
        self._load_config_to_ui()
        self._connect_signals()
    
    def _init_ui(self):
        """初始化UI"""
        layout = QVBoxLayout(self)
        
        # 创建标签页
        self.tab_widget = QTabWidget()
        self.tab_widget.addTab(self._create_interface_tab(), "界面")
        self.tab_widget.addTab(self._create_performance_tab(), "性能")
        self.tab_widget.addTab(self._create_data_tab(), "数据")
        self.tab_widget.addTab(self._create_alert_tab(), "告警")
        
        layout.addWidget(self.tab_widget)
        
        # 按钮栏
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        self.apply_button = QPushButton("应用")
        self.apply_button.setToolTip("立即应用设置，但不保存")
        
        self.save_button = QPushButton("保存")
        self.save_button.setToolTip("保存设置到配置文件")
        
        self.cancel_button = QPushButton("取消")
        self.cancel_button.setToolTip("取消修改并关闭")
        
        button_layout.addWidget(self.apply_button)
        button_layout.addWidget(self.save_button)
        button_layout.addWidget(self.cancel_button)
        
        layout.addLayout(button_layout)
    
    def _create_interface_tab(self) -> QWidget:
        """创建界面设置标签页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 基本设置组
        basic_group = QGroupBox("基本设置")
        basic_layout = QFormLayout()
        
        # 默认页面
        self.default_page_combo = QComboBox()
        self.default_page_combo.addItems(["实时监控", "数据分析"])
        basic_layout.addRow("默认启动页面:", self.default_page_combo)
        
        # 主题选择
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["优雅浅色", "专业深色"])
        basic_layout.addRow("主题:", self.theme_combo)
        
        # 布局模式
        self.layout_mode_combo = QComboBox()
        self.layout_mode_combo.addItems(["自动", "宽屏", "标准", "紧凑"])
        basic_layout.addRow("布局模式:", self.layout_mode_combo)
        
        basic_group.setLayout(basic_layout)
        layout.addWidget(basic_group)
        
        # 视觉效果组
        visual_group = QGroupBox("视觉效果")
        visual_layout = QFormLayout()
        
        # 动画效果
        self.animation_checkbox = QCheckBox("启用动画效果")
        visual_layout.addRow("", self.animation_checkbox)
        
        # 字体大小
        font_size_layout = QHBoxLayout()
        self.font_size_slider = QSlider(Qt.Horizontal)
        self.font_size_slider.setMinimum(80)
        self.font_size_slider.setMaximum(150)
        self.font_size_slider.setValue(100)
        self.font_size_slider.setTickPosition(QSlider.TicksBelow)
        self.font_size_slider.setTickInterval(10)
        
        self.font_size_label = QLabel("100%")
        font_size_layout.addWidget(self.font_size_slider)
        font_size_layout.addWidget(self.font_size_label)
        visual_layout.addRow("字体大小:", font_size_layout)
        
        # 高对比度模式
        self.high_contrast_checkbox = QCheckBox("启用高对比度模式")
        visual_layout.addRow("", self.high_contrast_checkbox)
        
        visual_group.setLayout(visual_layout)
        layout.addWidget(visual_group)
        
        # 辅助功能组
        accessibility_group = QGroupBox("辅助功能")
        accessibility_layout = QFormLayout()
        
        # 键盘导航
        self.keyboard_nav_checkbox = QCheckBox("启用键盘导航")
        accessibility_layout.addRow("", self.keyboard_nav_checkbox)
        
        accessibility_group.setLayout(accessibility_layout)
        layout.addWidget(accessibility_group)
        
        layout.addStretch()
        return widget
    
    def _create_performance_tab(self) -> QWidget:
        """创建性能设置标签页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 图表设置组
        chart_group = QGroupBox("图表设置")
        chart_layout = QFormLayout()
        
        # 刷新频率
        self.chart_refresh_spin = QSpinBox()
        self.chart_refresh_spin.setMinimum(1)
        self.chart_refresh_spin.setMaximum(10)
        self.chart_refresh_spin.setSuffix(" 秒")
        self.chart_refresh_spin.setToolTip("图表数据刷新频率，值越小更新越频繁")
        chart_layout.addRow("图表刷新频率:", self.chart_refresh_spin)
        
        chart_group.setLayout(chart_layout)
        layout.addWidget(chart_group)
        
        # 渲染设置组
        render_group = QGroupBox("渲染设置")
        render_layout = QFormLayout()
        
        # 最大FPS
        self.max_fps_spin = QSpinBox()
        self.max_fps_spin.setMinimum(10)
        self.max_fps_spin.setMaximum(60)
        self.max_fps_spin.setSuffix(" FPS")
        self.max_fps_spin.setToolTip("视频显示的最大帧率")
        render_layout.addRow("最大FPS:", self.max_fps_spin)
        
        # GPU加速
        self.gpu_acceleration_checkbox = QCheckBox("启用GPU加速")
        self.gpu_acceleration_checkbox.setToolTip("使用GPU加速图形渲染（需要支持的硬件）")
        render_layout.addRow("", self.gpu_acceleration_checkbox)
        
        render_group.setLayout(render_layout)
        layout.addWidget(render_group)
        
        layout.addStretch()
        return widget
    
    def _create_data_tab(self) -> QWidget:
        """创建数据设置标签页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 数据保留组
        retention_group = QGroupBox("数据保留")
        retention_layout = QFormLayout()
        
        # 保留时长
        self.retention_days_spin = QSpinBox()
        self.retention_days_spin.setMinimum(1)
        self.retention_days_spin.setMaximum(365)
        self.retention_days_spin.setSuffix(" 天")
        self.retention_days_spin.setToolTip("历史数据保留时长，超过此时长的数据将被自动清理")
        retention_layout.addRow("数据保留时长:", self.retention_days_spin)
        
        retention_group.setLayout(retention_layout)
        layout.addWidget(retention_group)
        
        # 导出设置组
        export_group = QGroupBox("导出设置")
        export_layout = QFormLayout()
        
        # 自动导出
        self.auto_export_checkbox = QCheckBox("启用自动导出")
        self.auto_export_checkbox.setToolTip("每天自动导出数据到文件")
        export_layout.addRow("", self.auto_export_checkbox)
        
        # 导出格式
        self.export_format_combo = QComboBox()
        self.export_format_combo.addItems(["Excel", "CSV", "JSON"])
        export_layout.addRow("默认导出格式:", self.export_format_combo)
        
        export_group.setLayout(export_layout)
        layout.addWidget(export_group)
        
        layout.addStretch()
        return widget
    
    def _create_alert_tab(self) -> QWidget:
        """创建告警设置标签页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 告警阈值组
        threshold_group = QGroupBox("告警阈值")
        threshold_layout = QFormLayout()
        
        # 专注率低阈值
        self.attention_threshold_spin = QDoubleSpinBox()
        self.attention_threshold_spin.setMinimum(0.0)
        self.attention_threshold_spin.setMaximum(1.0)
        self.attention_threshold_spin.setSingleStep(0.05)
        self.attention_threshold_spin.setDecimals(2)
        self.attention_threshold_spin.setSuffix(" (0-1)")
        self.attention_threshold_spin.setToolTip("课堂整体专注率低于此值时触发告警")
        threshold_layout.addRow("专注率低于:", self.attention_threshold_spin)
        
        # 走神率高阈值
        self.distraction_threshold_spin = QDoubleSpinBox()
        self.distraction_threshold_spin.setMinimum(0.0)
        self.distraction_threshold_spin.setMaximum(1.0)
        self.distraction_threshold_spin.setSingleStep(0.05)
        self.distraction_threshold_spin.setDecimals(2)
        self.distraction_threshold_spin.setSuffix(" (0-1)")
        self.distraction_threshold_spin.setToolTip("课堂整体走神率高于此值时触发告警")
        threshold_layout.addRow("走神率高于:", self.distraction_threshold_spin)
        
        # 低头率高阈值
        self.head_down_threshold_spin = QDoubleSpinBox()
        self.head_down_threshold_spin.setMinimum(0.0)
        self.head_down_threshold_spin.setMaximum(1.0)
        self.head_down_threshold_spin.setSingleStep(0.05)
        self.head_down_threshold_spin.setDecimals(2)
        self.head_down_threshold_spin.setSuffix(" (0-1)")
        self.head_down_threshold_spin.setToolTip("课堂整体低头率高于此值时触发告警")
        threshold_layout.addRow("低头率高于:", self.head_down_threshold_spin)
        
        threshold_group.setLayout(threshold_layout)
        layout.addWidget(threshold_group)
        
        # 告警行为组
        behavior_group = QGroupBox("告警行为")
        behavior_layout = QFormLayout()
        
        # 声音提示
        self.alert_sound_checkbox = QCheckBox("启用声音提示")
        behavior_layout.addRow("", self.alert_sound_checkbox)
        
        # 弹窗提示
        self.alert_popup_checkbox = QCheckBox("启用弹窗提示")
        behavior_layout.addRow("", self.alert_popup_checkbox)
        
        behavior_group.setLayout(behavior_layout)
        layout.addWidget(behavior_group)
        
        layout.addStretch()
        return widget
    
    def _load_config_to_ui(self):
        """将配置加载到UI控件"""
        # 界面设置
        self.default_page_combo.setCurrentText("实时监控" if self.config.default_page == "monitor" else "数据分析")
        
        theme_map = {"elegant_light": "优雅浅色", "elegant_dark": "专业深色"}
        self.theme_combo.setCurrentText(theme_map.get(self.config.theme, "优雅浅色"))
        
        layout_map = {"auto": "自动", "wide": "宽屏", "standard": "标准", "compact": "紧凑"}
        self.layout_mode_combo.setCurrentText(layout_map.get(self.config.layout_mode, "自动"))
        
        self.animation_checkbox.setChecked(self.config.animation_enabled)
        
        font_size_percent = int(self.config.font_size_scale * 100)
        self.font_size_slider.setValue(font_size_percent)
        self.font_size_label.setText(f"{font_size_percent}%")
        
        self.high_contrast_checkbox.setChecked(self.config.high_contrast_mode)
        self.keyboard_nav_checkbox.setChecked(self.config.keyboard_navigation_enabled)
        
        # 性能设置
        self.chart_refresh_spin.setValue(self.config.chart_refresh_interval)
        self.max_fps_spin.setValue(self.config.max_fps)
        self.gpu_acceleration_checkbox.setChecked(self.config.enable_gpu_acceleration)
        
        # 数据设置
        self.retention_days_spin.setValue(self.config.data_retention_days)
        self.auto_export_checkbox.setChecked(self.config.auto_export_enabled)
        
        export_format_map = {"excel": "Excel", "csv": "CSV", "json": "JSON"}
        self.export_format_combo.setCurrentText(export_format_map.get(self.config.export_format, "Excel"))
        
        # 告警设置
        self.attention_threshold_spin.setValue(self.config.alert_thresholds.get("attention_rate_low", 0.5))
        self.distraction_threshold_spin.setValue(self.config.alert_thresholds.get("distraction_rate_high", 0.3))
        self.head_down_threshold_spin.setValue(self.config.alert_thresholds.get("head_down_rate_high", 0.2))
        self.alert_sound_checkbox.setChecked(self.config.alert_sound_enabled)
        self.alert_popup_checkbox.setChecked(self.config.alert_popup_enabled)
    
    def _save_ui_to_config(self):
        """将UI控件的值保存到配置对象"""
        # 界面设置
        self.config.default_page = "monitor" if self.default_page_combo.currentText() == "实时监控" else "dashboard"
        
        theme_reverse_map = {"优雅浅色": "elegant_light", "专业深色": "elegant_dark"}
        self.config.theme = theme_reverse_map.get(self.theme_combo.currentText(), "elegant_light")
        
        layout_reverse_map = {"自动": "auto", "宽屏": "wide", "标准": "standard", "紧凑": "compact"}
        self.config.layout_mode = layout_reverse_map.get(self.layout_mode_combo.currentText(), "auto")
        
        self.config.animation_enabled = self.animation_checkbox.isChecked()
        self.config.font_size_scale = self.font_size_slider.value() / 100.0
        self.config.high_contrast_mode = self.high_contrast_checkbox.isChecked()
        self.config.keyboard_navigation_enabled = self.keyboard_nav_checkbox.isChecked()
        
        # 性能设置
        self.config.chart_refresh_interval = self.chart_refresh_spin.value()
        self.config.max_fps = self.max_fps_spin.value()
        self.config.enable_gpu_acceleration = self.gpu_acceleration_checkbox.isChecked()
        
        # 数据设置
        self.config.data_retention_days = self.retention_days_spin.value()
        self.config.auto_export_enabled = self.auto_export_checkbox.isChecked()
        
        export_format_reverse_map = {"Excel": "excel", "CSV": "csv", "JSON": "json"}
        self.config.export_format = export_format_reverse_map.get(self.export_format_combo.currentText(), "excel")
        
        # 告警设置
        self.config.alert_thresholds = {
            "attention_rate_low": self.attention_threshold_spin.value(),
            "distraction_rate_high": self.distraction_threshold_spin.value(),
            "head_down_rate_high": self.head_down_threshold_spin.value(),
        }
        self.config.alert_sound_enabled = self.alert_sound_checkbox.isChecked()
        self.config.alert_popup_enabled = self.alert_popup_checkbox.isChecked()
    
    def _connect_signals(self):
        """连接信号和槽"""
        self.apply_button.clicked.connect(self._on_apply)
        self.save_button.clicked.connect(self._on_save)
        self.cancel_button.clicked.connect(self._on_cancel)
        
        # 字体大小滑块
        self.font_size_slider.valueChanged.connect(
            lambda value: self.font_size_label.setText(f"{value}%")
        )
    
    def _on_apply(self):
        """应用设置"""
        try:
            # 保存UI到配置
            self._save_ui_to_config()
            
            # 验证配置
            is_valid, error_msg = self.config.validate()
            if not is_valid:
                QMessageBox.warning(self, "配置错误", f"配置验证失败：\n{error_msg}")
                return
            
            # 发送应用信号
            self.settings_applied.emit(self.config)
            
            QMessageBox.information(self, "成功", "设置已应用")
            logger.info("设置已应用")
            
        except Exception as e:
            logger.error(f"应用设置失败: {e}", exc_info=True)
            QMessageBox.critical(self, "错误", f"应用设置失败：\n{str(e)}")
    
    def _on_save(self):
        """保存设置"""
        try:
            # 保存UI到配置
            self._save_ui_to_config()
            
            # 验证配置
            is_valid, error_msg = self.config.validate()
            if not is_valid:
                QMessageBox.warning(self, "配置错误", f"配置验证失败：\n{error_msg}")
                return
            
            # 保存到文件
            config_path = "config/ui_config.yaml"
            if self.config.save_to_yaml(config_path):
                # 发送保存信号
                self.settings_saved.emit()
                
                QMessageBox.information(self, "成功", f"设置已保存到 {config_path}")
                logger.info(f"设置已保存到 {config_path}")
                
                # 关闭对话框
                self.accept()
            else:
                QMessageBox.critical(self, "错误", "保存设置失败，请查看日志")
            
        except Exception as e:
            logger.error(f"保存设置失败: {e}", exc_info=True)
            QMessageBox.critical(self, "错误", f"保存设置失败：\n{str(e)}")
    
    def _on_cancel(self):
        """取消设置"""
        # 恢复原始配置
        self.config = UIConfig.from_dict(self.original_config.to_dict())
        self.reject()
    
    def get_config(self) -> UIConfig:
        """
        获取当前配置
        
        Returns:
            当前的UIConfig对象
        """
        return self.config
