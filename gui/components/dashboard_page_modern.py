"""
DashboardPage - 数据分析页（现代化版本）

显示行为分布饼图、趋势图和统计摘要。
"""

import logging
from typing import Optional, Dict, List
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QPushButton, QComboBox, QFrame, QFileDialog, QMessageBox)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont

from gui.components.page_base import PageBase
from gui.components.gradient_card import GradientCard
from gui.components.metrics_card import MetricsCard
from gui.utils.chart_manager import ChartManager
from gui.utils.data_export_manager import DataExportManager

logger = logging.getLogger(__name__)


class DashboardPage(PageBase):
    """数据分析页
    
    显示行为分布、专注率趋势和统计摘要。
    支持学生筛选和数据导出功能。
    """
    
    student_selected = pyqtSignal(str)
    export_clicked = pyqtSignal()
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        
        # 统计数据
        self._stats: Dict[str, float] = {
            "average": 0.0,
            "highest": 0.0,
            "lowest": 0.0
        }
        
        # 行为分布数据
        self._behavior_data: Dict[str, int] = {}
        
        # 趋势数据
        self._trend_data: Dict = {
            "timestamps": [],
            "values": []
        }
        
        # 创建图表管理器
        self._chart_manager = ChartManager(self)
        
        self._setup_ui()
        logger.info("DashboardPage初始化完成")
    
    def _setup_ui(self):
        """设置UI"""
        self._main_layout = QVBoxLayout(self)
        self._main_layout.setContentsMargins(24, 24, 24, 24)
        self._main_layout.setSpacing(20)
        
        # 顶部工具栏
        toolbar = QHBoxLayout()
        toolbar.setSpacing(12)
        
        # 学生选择器
        selector_label = QLabel("👥 学生选择:")
        selector_label.setStyleSheet("color: #f5f5f7; font-size: 14px; font-weight: bold;")
        toolbar.addWidget(selector_label)
        
        self._student_selector = QComboBox()
        self._student_selector.addItem("📊 全部学生数据")
        self._student_selector.setMinimumWidth(200)
        self._student_selector.setStyleSheet("""
            QComboBox {
                background-color: #2d2d2f;
                color: #f5f5f7;
                border: 1px solid #48484a;
                border-radius: 8px;
                padding: 8px 12px;
                font-size: 14px;
            }
            QComboBox:hover {
                border-color: #6366f1;
            }
            QComboBox::drop-down {
                border: none;
            }
        """)
        self._student_selector.currentTextChanged.connect(self.student_selected.emit)
        toolbar.addWidget(self._student_selector)
        
        toolbar.addStretch()
        
        # 导出按钮
        self._export_button = QPushButton("📊 导出数据")
        self._export_button.setFixedHeight(40)
        self._export_button.setMinimumWidth(120)
        self._export_button.setStyleSheet("""
            QPushButton {
                background-color: #6366f1;
                color: #ffffff;
                border: none;
                border-radius: 8px;
                font-size: 14px;
                font-weight: bold;
                padding: 0 16px;
            }
            QPushButton:hover {
                background-color: #8b5cf6;
            }
            QPushButton:pressed {
                background-color: #5b21b6;
            }
        """)
        self._export_button.clicked.connect(self.export_data)
        toolbar.addWidget(self._export_button)
        
        self._main_layout.addLayout(toolbar)
        
        # 统计摘要卡片（移到顶部）
        self._summary_layout = QHBoxLayout()
        self._summary_layout.setSpacing(16)
        
        self._avg_card = MetricsCard("📊", "🎯 平均专注率", "blue", self)
        self._max_card = MetricsCard("📈", "⭐ 最高专注率", "green", self)
        self._min_card = MetricsCard("📉", "⚠️ 最低专注率", "orange", self)
        
        self._summary_layout.addWidget(self._avg_card)
        self._summary_layout.addWidget(self._max_card)
        self._summary_layout.addWidget(self._min_card)
        
        self._main_layout.addLayout(self._summary_layout)
        
        # 图表区域
        self._charts_layout = QHBoxLayout()
        self._charts_layout.setSpacing(16)
        
        # 行为分布图卡片
        self._pie_card = self._create_chart_card("📊 行为分布分析", "🔍 实时显示学生各类行为的分布情况 | 点击扇区查看详情")
        
        # 专注率趋势图卡片
        self._line_card = self._create_chart_card("📈 专注率趋势分析", "📉 显示专注率随时间的变化趋势 | 鼠标悬停查看数值")
        
        self._charts_layout.addWidget(self._pie_card, 1)
        self._charts_layout.addWidget(self._line_card, 1)
        
        self._main_layout.addLayout(self._charts_layout, 1)
    
    def _create_chart_card(self, title: str, description: str) -> QFrame:
        """创建图表卡片
        
        Args:
            title: 卡片标题
            description: 卡片描述
            
        Returns:
            图表卡片组件
        """
        card = QFrame(self)
        card.setFrameShape(QFrame.StyledPanel)
        card.setStyleSheet("""
            QFrame {
                background-color: #2d2d2f;
                border-radius: 16px;
            }
        """)
        card.setMinimumHeight(350)
        
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)
        
        # 标题
        title_label = QLabel(title)
        title_label.setStyleSheet("color: #f5f5f7; font-size: 18px; font-weight: bold;")
        layout.addWidget(title_label)
        
        # 描述
        desc_label = QLabel(f"✨ {description}")
        desc_label.setStyleSheet("color: #6366f1; font-size: 13px; font-weight: bold;")
        layout.addWidget(desc_label)
        
        # 创建图表容器
        chart_container = QWidget()
        chart_layout = QVBoxLayout(chart_container)
        chart_layout.setContentsMargins(0, 0, 0, 0)
        
        # 根据标题创建对应的图表
        if "行为分布" in title:
            # 创建饼图
            pie_chart = self._chart_manager.create_pie_chart(chart_container)
            chart_layout.addWidget(pie_chart)
            self._pie_chart_widget = pie_chart
        elif "专注率趋势" in title:
            # 创建折线图
            line_chart = self._chart_manager.create_line_chart(chart_container)
            chart_layout.addWidget(line_chart)
            self._line_chart_widget = line_chart
        
        layout.addWidget(chart_container, 1)
        
        return card
    
    def update_statistics(self, average: float, highest: float, lowest: float):
        """更新统计数据
        
        Args:
            average: 平均专注率
            highest: 最高专注率
            lowest: 最低专注率
        """
        self._stats["average"] = average
        self._stats["highest"] = highest
        self._stats["lowest"] = lowest
        
        self._avg_card.update_value(f"{average:.1f}%")
        self._max_card.update_value(f"{highest:.1f}%")
        self._min_card.update_value(f"{lowest:.1f}%")
        
        logger.debug(f"更新统计数据: 平均={average}%, 最高={highest}%, 最低={lowest}%")
    
    def add_student(self, student_id: str):
        """添加学生到选择器
        
        Args:
            student_id: 学生ID
        """
        self._student_selector.addItem(student_id)
        logger.debug(f"添加学生: {student_id}")
    
    def clear_students(self):
        """清空学生列表"""
        self._student_selector.clear()
        self._student_selector.addItem("全部学生")
        logger.debug("清空学生列表")
    
    def update_pie_chart(self, data: Dict[str, int]):
        """更新饼图数据
        
        Args:
            data: 行为统计数据，格式为 {'专注': 45, '低头': 20, ...}
        """
        self._behavior_data = data.copy()  # 保存数据用于导出
        self._chart_manager.update_pie_chart(data)
        logger.debug(f"更新饼图数据: {data}")
    
    def update_line_chart(self, timestamps: List[str], values: List[float]):
        """更新折线图数据
        
        Args:
            timestamps: 时间戳列表，如 ['09:00', '09:30', '10:00']
            values: 数值列表，如 [75.5, 78.2, 82.1]
        """
        self._trend_data = {
            "timestamps": timestamps.copy(),
            "values": values.copy()
        }  # 保存数据用于导出
        self._chart_manager.update_line_chart(timestamps, values)
        logger.debug(f"更新折线图数据: {len(timestamps)}个数据点")
    
    def export_data(self):
        """导出数据到文件
        
        弹出文件保存对话框，让用户选择保存路径和格式。
        支持CSV和Excel格式。
        """
        try:
            # 检查是否有数据可导出
            if not self._behavior_data and not self._trend_data.get("timestamps"):
                QMessageBox.warning(
                    self,
                    "⚠️ 无可导出数据",
                    "📊 当前没有可导出的数据，请先启动分析并加载数据。\n\n💡 提示：点击'开始分析'按钮开始检测学生行为。"
                )
                logger.warning("尝试导出数据但没有可用数据")
                return
            
            # 弹出文件保存对话框
            file_path, selected_filter = QFileDialog.getSaveFileName(
                self,
                "导出数据",
                "",
                "Excel文件 (*.xlsx);;CSV文件 (*.csv)"
            )
            
            # 用户取消了对话框
            if not file_path:
                logger.info("用户取消了数据导出")
                return
            
            # 确定导出格式
            if file_path.endswith('.xlsx'):
                export_format = 'excel'
            elif file_path.endswith('.csv'):
                export_format = 'csv'
            else:
                # 根据选择的过滤器添加扩展名
                if 'xlsx' in selected_filter:
                    file_path += '.xlsx'
                    export_format = 'excel'
                else:
                    file_path += '.csv'
                    export_format = 'csv'
            
            # 准备统计数据
            stats = {
                '平均专注率': f"{self._stats['average']:.1f}%",
                '最高专注率': f"{self._stats['highest']:.1f}%",
                '最低专注率': f"{self._stats['lowest']:.1f}%"
            }
            
            # 执行导出
            success = DataExportManager.export_dashboard_data(
                stats=stats,
                behavior_data=self._behavior_data,
                trend_data=self._trend_data,
                file_path=file_path,
                format=export_format
            )
            
            # 显示结果
            if success:
                QMessageBox.information(
                    self,
                    "✅ 导出成功",
                    f"🎉 数据已成功导出到:\n{file_path}\n\n📁 你可以在文件管理器中打开该文件。"
                )
                logger.info(f"数据导出成功: {file_path}")
            else:
                QMessageBox.critical(
                    self,
                    "❌ 导出失败",
                    "📊 数据导出失败，请检查文件路径和权限。\n\n💡 常见原因：\n• 文件路径不存在\n• 没有写入权限\n• 磁盘空间不足\n\n详细信息请查看日志。"
                )
                logger.error(f"数据导出失败: {file_path}")
                
        except Exception as e:
            QMessageBox.critical(
                self,
                "❌ 导出错误",
                f"🚨 导出过程中发生错误:\n{str(e)}\n\n💡 请检查日志文件获取更多信息。"
            )
            logger.error(f"导出数据时发生异常: {str(e)}", exc_info=True)
    
    def on_theme_changed(self, theme_name: str):
        """主题改变时调用
        
        Args:
            theme_name: 主题名称 ("dark", "light")
        """
        super().on_theme_changed(theme_name)
        self._chart_manager.apply_theme(theme_name)
        logger.info(f"DashboardPage主题已切换: {theme_name}")
    
    def apply_layout_mode(self, mode: str):
        """应用布局模式
        
        Args:
            mode: 布局模式 ("wide", "standard", "compact")
        """
        super().apply_layout_mode(mode)
        
        if mode == "compact":
            # 紧凑模式：图表垂直排列
            self._charts_layout.setDirection(QVBoxLayout.TopToBottom)
            self._summary_layout.setDirection(QVBoxLayout.TopToBottom)
        else:
            # 宽屏和标准模式：图表水平排列
            self._charts_layout.setDirection(QHBoxLayout.LeftToRight)
            self._summary_layout.setDirection(QHBoxLayout.LeftToRight)
        
        logger.info(f"DashboardPage布局模式已应用: {mode}")
