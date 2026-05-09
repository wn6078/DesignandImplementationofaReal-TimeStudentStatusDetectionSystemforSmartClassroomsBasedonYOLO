"""
SettingsPage - 设置页

提供主题设置、检测参数配置和告警规则设置。
"""

import logging
import json
import os
from typing import Optional, Dict, Any
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QPushButton, QRadioButton, QComboBox, QSlider,
                             QSpinBox, QCheckBox, QGroupBox, QMessageBox)
from PyQt5.QtCore import Qt, pyqtSignal

from gui.components.page_base import PageBase
from gui.components.gradient_card import GradientCard

logger = logging.getLogger(__name__)

# 配置文件路径
SETTINGS_FILE = "config/user_settings.json"
DEFAULT_SETTINGS = {
    'theme': 'dark',
    'language': 0,
    'confidence_threshold': 0.5,
    'detection_interval': 30,
    'alert_rules': ["⏱️ 低头超过2分钟", "📱 使用手机/电子设备", "😴 睡觉/趴桌"]
}


class SettingsPage(PageBase):
    """设置页"""
    
    settings_changed = pyqtSignal(dict)
    restart_required = pyqtSignal()  # 需要重启应用的信号
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._current_settings = {}
        self._setup_ui()
        self._load_settings()
        logger.info("SettingsPage初始化完成")
    
    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        
        # 外观设置
        appearance_card = GradientCard(["#f5f5f7", "#e8e8ed"], "vertical", 16)
        
        # 直接添加组件到卡片（使用默认布局）
        title_label = QLabel("🎨 外观设置 | 自定义界面风格")
        appearance_card.add_widget(title_label)
        
        # 主题选择容器
        theme_widget = QWidget()
        theme_layout = QHBoxLayout(theme_widget)
        theme_layout.setContentsMargins(0, 0, 0, 0)
        self._dark_radio = QRadioButton("🌙 深色主题")
        self._light_radio = QRadioButton("☀️ 浅色主题")
        self._dark_radio.setChecked(True)
        theme_layout.addWidget(QLabel("主题:"))
        theme_layout.addWidget(self._dark_radio)
        theme_layout.addWidget(self._light_radio)
        theme_layout.addStretch()
        appearance_card.add_widget(theme_widget)
        
        # 语言选择容器
        lang_widget = QWidget()
        lang_layout = QHBoxLayout(lang_widget)
        lang_layout.setContentsMargins(0, 0, 0, 0)
        self._lang_combo = QComboBox()
        self._lang_combo.addItems(["🇨🇳 简体中文", "🇬🇧 English"])
        lang_layout.addWidget(QLabel("语言:"))
        lang_layout.addWidget(self._lang_combo)
        lang_layout.addStretch()
        appearance_card.add_widget(lang_widget)
        
        layout.addWidget(appearance_card)
        
        # 检测参数
        detection_card = GradientCard(["#f5f5f7", "#e8e8ed"], "vertical", 16)
        
        # 直接添加组件到卡片
        detection_title = QLabel("⚙️ 检测参数 | 调整识别精度")
        detection_card.add_widget(detection_title)
        
        # 置信度阈值容器
        confidence_widget = QWidget()
        confidence_layout = QHBoxLayout(confidence_widget)
        confidence_layout.setContentsMargins(0, 0, 0, 0)
        self._confidence_slider = QSlider(Qt.Horizontal)
        self._confidence_slider.setRange(0, 100)
        self._confidence_slider.setValue(50)
        confidence_layout.addWidget(QLabel("置信度阈值:"))
        confidence_layout.addWidget(self._confidence_slider)
        detection_card.add_widget(confidence_widget)
        
        # 检测间隔容器
        interval_widget = QWidget()
        interval_layout = QHBoxLayout(interval_widget)
        interval_layout.setContentsMargins(0, 0, 0, 0)
        self._interval_spin = QSpinBox()
        self._interval_spin.setRange(10, 1000)
        self._interval_spin.setValue(30)
        interval_layout.addWidget(QLabel("检测间隔(ms):"))
        interval_layout.addWidget(self._interval_spin)
        interval_layout.addStretch()
        detection_card.add_widget(interval_widget)
        
        layout.addWidget(detection_card)
        
        # 告警规则
        alert_card = GradientCard(["#f5f5f7", "#e8e8ed"], "vertical", 16)
        
        # 直接添加组件到卡片
        alert_title = QLabel("🔔 告警规则 | 选择需要监控的行为")
        alert_card.add_widget(alert_title)
        
        self._alert_checks = []
        for rule in ["⏱️ 低头超过2分钟", "📱 使用手机/电子设备", "😴 睡觉/趴桌"]:
            check = QCheckBox(rule)
            check.setChecked(True)
            self._alert_checks.append(check)
            alert_card.add_widget(check)
        
        layout.addWidget(alert_card)
        
        # 按钮
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        self._save_button = QPushButton("💾 保存设置")
        self._reset_button = QPushButton("🔄 恢复默认")
        button_layout.addWidget(self._save_button)
        button_layout.addWidget(self._reset_button)
        layout.addLayout(button_layout)
        
        layout.addStretch()
        
        # 连接按钮信号
        self._save_button.clicked.connect(self._on_save_clicked)
        self._reset_button.clicked.connect(self._on_reset_clicked)
    
    def _on_save_clicked(self):
        """保存设置"""
        # 验证设置
        validation_result = self._validate_settings()
        if not validation_result['valid']:
            QMessageBox.warning(self, "设置验证失败", validation_result['message'])
            logger.warning(f"设置验证失败: {validation_result['message']}")
            return
        
        settings = {
            'theme': 'dark' if self._dark_radio.isChecked() else 'light',
            'language': self._lang_combo.currentIndex(),
            'confidence_threshold': self._confidence_slider.value() / 100.0,
            'detection_interval': self._interval_spin.value(),
            'alert_rules': [check.text() for check in self._alert_checks if check.isChecked()]
        }
        
        # 检查是否需要重启
        restart_required = self._check_restart_required(settings)
        
        # 保存设置到文件
        if self._save_settings_to_file(settings):
            self._current_settings = settings
            self.settings_changed.emit(settings)
            logger.info(f"✅ 设置已保存: {settings}")
            
            # 显示成功提示
            QMessageBox.information(self, "保存成功", "设置已保存")
            
            # 如果需要重启，显示重启提示
            if restart_required:
                reply = QMessageBox.question(
                    self,
                    "需要重启",
                    "某些设置修改后需要重启应用才能生效。是否立即重启？",
                    QMessageBox.Yes | QMessageBox.No
                )
                if reply == QMessageBox.Yes:
                    self.restart_required.emit()
        else:
            QMessageBox.critical(self, "保存失败", "设置保存失败，请检查文件权限")
            logger.error("设置保存失败")
    
    def _on_reset_clicked(self):
        """恢复默认值"""
        reply = QMessageBox.question(
            self,
            "确认恢复",
            "确定要恢复所有设置为默认值吗？",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self._dark_radio.setChecked(True)
            self._lang_combo.setCurrentIndex(0)
            self._confidence_slider.setValue(50)
            self._interval_spin.setValue(30)
            for check in self._alert_checks:
                check.setChecked(True)
            logger.info("🔄 设置已恢复默认值")
    
    def _validate_settings(self) -> Dict[str, Any]:
        """验证设置的有效性
        
        Returns:
            {'valid': bool, 'message': str}
        """
        # 验证置信度阈值
        confidence = self._confidence_slider.value() / 100.0
        if not (0.0 <= confidence <= 1.0):
            return {'valid': False, 'message': '置信度阈值必须在0-100之间'}
        
        # 验证检测间隔
        interval = self._interval_spin.value()
        if not (10 <= interval <= 1000):
            return {'valid': False, 'message': '检测间隔必须在10-1000ms之间'}
        
        # 验证至少选择一个告警规则
        selected_rules = [check for check in self._alert_checks if check.isChecked()]
        if not selected_rules:
            return {'valid': False, 'message': '至少需要选择一个告警规则'}
        
        return {'valid': True, 'message': ''}
    
    def _check_restart_required(self, new_settings: Dict[str, Any]) -> bool:
        """检查是否需要重启应用
        
        Args:
            new_settings: 新的设置字典
            
        Returns:
            True 如果需要重启，False 否则
        """
        # 检查主题是否改变
        if self._current_settings.get('theme') != new_settings.get('theme'):
            return True
        
        # 检查语言是否改变
        if self._current_settings.get('language') != new_settings.get('language'):
            return True
        
        # 检查检测间隔是否改变（需要重启检测模块）
        if self._current_settings.get('detection_interval') != new_settings.get('detection_interval'):
            return True
        
        return False
    
    def _save_settings_to_file(self, settings: Dict[str, Any]) -> bool:
        """保存设置到配置文件
        
        Args:
            settings: 设置字典
            
        Returns:
            True 如果保存成功，False 否则
        """
        try:
            # 确保配置目录存在
            os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
            
            # 保存到JSON文件
            with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
                json.dump(settings, f, ensure_ascii=False, indent=2)
            
            logger.info(f"设置已保存到文件: {SETTINGS_FILE}")
            return True
        except Exception as e:
            logger.error(f"保存设置文件失败: {str(e)}")
            return False
    
    def _load_settings(self):
        """从配置文件加载设置"""
        try:
            if os.path.exists(SETTINGS_FILE):
                with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                    settings = json.load(f)
                    self._current_settings = settings
                    self._apply_loaded_settings(settings)
                    logger.info(f"设置已从文件加载: {SETTINGS_FILE}")
            else:
                # 使用默认设置
                self._current_settings = DEFAULT_SETTINGS.copy()
                logger.info("使用默认设置")
        except Exception as e:
            logger.error(f"加载设置文件失败: {str(e)}，使用默认设置")
            self._current_settings = DEFAULT_SETTINGS.copy()
    
    def _apply_loaded_settings(self, settings: Dict[str, Any]):
        """应用加载的设置到UI
        
        Args:
            settings: 设置字典
        """
        try:
            # 应用主题设置
            theme = settings.get('theme', 'dark')
            if theme == 'dark':
                self._dark_radio.setChecked(True)
            else:
                self._light_radio.setChecked(True)
            
            # 应用语言设置
            language = settings.get('language', 0)
            self._lang_combo.setCurrentIndex(language)
            
            # 应用置信度阈值
            confidence = settings.get('confidence_threshold', 0.5)
            self._confidence_slider.setValue(int(confidence * 100))
            
            # 应用检测间隔
            interval = settings.get('detection_interval', 30)
            self._interval_spin.setValue(interval)
            
            # 应用告警规则
            alert_rules = settings.get('alert_rules', DEFAULT_SETTINGS['alert_rules'])
            for check in self._alert_checks:
                check.setChecked(check.text() in alert_rules)
            
            logger.info("设置已应用到UI")
        except Exception as e:
            logger.error(f"应用设置失败: {str(e)}")
    
    def apply_layout_mode(self, mode: str):
        """应用布局模式"""
        super().apply_layout_mode(mode)
