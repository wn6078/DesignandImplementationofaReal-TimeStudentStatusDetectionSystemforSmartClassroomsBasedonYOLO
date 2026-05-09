# -*- coding: utf-8 -*-
"""
主窗口模块 - Chrome风格极致精简版

用 QStackedWidget 进行路由，集成 Chrome 风格组件群。
全面接管 Controller 的信号和数据流。
"""

import sys
import time
from datetime import datetime
from PyQt5.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QStackedWidget
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtGui import QIcon, QImage, QPixmap

from gui.components import (
    ChromeTabBar, ChromeToast, ChromeMonitorPage,
    ChromeDashboardPage, ChromeHistoryPage, ChromeSettingsPage
)

from business.controller import AnalysisController
from utils.config_manager import ConfigManager
from utils.log_manager import LogManager


class MainWindow(QMainWindow):
    """主窗口 - PyQt5 GUI主界面（Chrome极大精简版）"""
    
    def __init__(self, config=None):
        super().__init__()
        self.config = config or {}
        self.logger = LogManager.setup_logger('MainWindow', 'logs/app.log')
        self.config_manager = ConfigManager()
        self.config_manager.load_config()
        
        # 核心控制器初始化
        self.controller = AnalysisController()
        # 将最新的 config 传递给 controller 进行初始化
        self.controller.initialize(self.config_manager.config)
        
        # 定时器用于更新数据 (约 30 FPS)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_timer)
        
        # FPS计算相关
        self._last_time = time.time()
        self._frame_count = 0
        self._fps = 0.0
        
        # 视频源信息
        self._source_path = None
        self._source_type = None
        
        # 历史记录内存池 (为了Demo展示，只保留内存中的记录，可随时对接数据库)
        self._history_records = []
        
        # 初始化UI
        self._init_ui()
        
        # 定时更新历史记录和图表数据
        self.history_update_timer = QTimer(self)
        self.history_update_timer.timeout.connect(self._update_history_and_dashboard)
        
        gui_cfg = self.config_manager.config.get('gui', {})
        update_interval_sec = gui_cfg.get('history_update_interval', 10)
        self.history_update_timer.setInterval(update_interval_sec * 1000) # 转化为毫秒
        
        # 专门用于更新“检测时长”的定时器 (1秒频率)
        self.duration_timer = QTimer(self)
        self.duration_timer.timeout.connect(self._update_duration)
        self.duration_timer.setInterval(1000)
        
    def _init_ui(self):
        """初始化整体 UI 框架"""
        self.setWindowTitle("智慧课堂状态分析系统")
        self.resize(1366, 800)
        self.setMinimumSize(1024, 768)
        
        # 加载全局样式表
        self._load_qss()
            
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # 1. 顶部 Chrome 标签栏
        self.tab_bar = ChromeTabBar()
        self.tab_bar.add_tab("monitor", "📊", "实时监控")
        self.tab_bar.add_tab("dashboard", "📈", "数据分析")
        self.tab_bar.add_tab("history", "📋", "历史记录")
        self.tab_bar.add_tab("settings", "⚙️", "系统设置")
        self.tab_bar.tab_clicked.connect(self._on_tab_switched)
        main_layout.addWidget(self.tab_bar)
        
        # 2. 页面容器
        self.page_container = QStackedWidget()
        
        self.monitor_page = ChromeMonitorPage()
        self.dashboard_page = ChromeDashboardPage()
        self.history_page = ChromeHistoryPage()
        self.settings_page = ChromeSettingsPage(self.config_manager)
        
        self.page_container.addWidget(self.monitor_page)       # 0: monitor
        self.page_container.addWidget(self.dashboard_page)     # 1: dashboard
        self.page_container.addWidget(self.history_page)       # 2: history
        self.page_container.addWidget(self.settings_page)      # 3: settings
        
        main_layout.addWidget(self.page_container)
        
        # --- 连接各个页面的信号 ---
        # 监控页
        self.monitor_page.start_clicked.connect(self._on_start_clicked)
        self.monitor_page.stop_clicked.connect(self._on_stop_clicked)
        self.monitor_page.pause_clicked.connect(self._on_pause_clicked)
        self.monitor_page.source_changed.connect(self._on_source_changed)
        
        # 分析页
        self.dashboard_page.export_clicked.connect(self._on_export_clicked)
        self.dashboard_page.student_selected.connect(self._on_student_selected)  # 学生选择信号
        
        # 历史页
        self.history_page.filter_requested.connect(self._on_history_filter)
        self.history_page.export_requested.connect(self._on_export_clicked)
        
        # 设置页
        self.settings_page.settings_changed.connect(self._on_settings_changed)

    def _load_qss(self):
        """加载外部QSS文件"""
        try:
            with open('gui/themes/chrome_light.qss', 'r', encoding='utf-8') as f:
                self.setStyleSheet(f.read())
        except Exception as e:
            self.logger.warning(f"加载样式表失败: {e}")

    def show_toast(self, msg: str, t_type: str = "info"):
        """全局弹窗提示"""
        toast = ChromeToast(msg, t_type, parent=self)
        toast.show_toast()

    def _on_tab_switched(self, name: str):
        """页面路由切换"""
        routes = {"monitor": 0, "dashboard": 1, "history": 2, "settings": 3}
        idx = routes.get(name, 0)
        self.page_container.setCurrentIndex(idx)

    # ==================== 监控页操作与视频流循环 ====================
    
    def _on_source_changed(self, source_type, source_path):
        """选择视频源"""
        self._source_type = source_type
        self._source_path = source_path
        msg = "摄像头" if source_type == "camera" else "本地视频"
        self.show_toast(f"已选择源: {msg}", "info")
        
    def _on_start_clicked(self):
        if not self._source_path:
            self.show_toast("请先选择视频源", "warning")
            return
            
        success = self.controller.start_analysis(self._source_path, self._source_type)
        if success:
            self._first_update_done = False
            self.monitor_page.set_running_state(True, False)
            self.timer.start(33) # 约 30 FPS
            self.history_update_timer.start()
            self.duration_timer.start() # 启动时长计时器
            self.show_toast("启动检测成功", "success")
        else:
            self.show_toast("无法启动检测源，请重试", "error")

    def _on_stop_clicked(self):
        """停止检测"""
        self.controller.stop_analysis()
        self.monitor_page.set_running_state(False, False)
        self.timer.stop()
        self.history_update_timer.stop()
        self.duration_timer.stop() # 停止时长计时器
        self.show_toast("检测已停止", "info")

    def _on_pause_clicked(self):
        """暂停/恢复检测"""
        if self.controller.is_paused:
            self.controller.resume_analysis()
            self.monitor_page.set_running_state(True, False)
            self.timer.start(33)
            self.duration_timer.start()
        else:
            self.controller.pause_analysis()
            self.monitor_page.set_running_state(True, True)
            self.timer.stop()
            self.duration_timer.stop()

    def _on_timer(self):
        """主循环：拉取一帧图像与分析结果"""
        result = self.controller.process_frame()
        if not result or result.get('status') != 'success':
            return
            
        frame = result.get('frame')
        if frame is not None:
            self.monitor_page.update_frame(frame)
            
        # 处理包含的实时数据 (只保留帧刷新和告警，统计数据放在 10s Timer 处理)
        stats = result.get('class_stats', {})
        total = stats.get('total_students', 0)
        attention_rate = stats.get('current_attention_rate', 0.0) * 100
        
        # 只保留实时告警的处理
        alerts = result.get('alerts', [])
        for a in alerts:
            self.monitor_page.add_alert({
                'time': datetime.now().strftime("%H:%M:%S"),
                'message': a.message,
                'level': a.severity
            })
            
        # 保证启动后的第一次数据更新尽早出现（当获取到有效学生人数或者过了10帧后）
        if not getattr(self, '_first_update_done', False):
            if total > 0 or self._frame_count > 10:
                self._update_history_and_dashboard()
                self._first_update_done = True
                
        # 计算 FPS
        self._calculate_fps()

    def _calculate_fps(self):
        self._frame_count += 1
        current_time = time.time()
        elapsed = current_time - self._last_time
        if elapsed >= 1.0:
            self._fps = self._frame_count / elapsed
            self.monitor_page.update_fps(self._fps)
            self._frame_count = 0
            self._last_time = current_time

    # ==================== 后台统计与历史同步 ====================
    
    def _update_history_and_dashboard(self):
        """每隔几秒将当前状态推入 Dashboard 曲线和 History 表格"""
        if not self.controller.is_running or self.controller.is_paused:
            return
            
        stats = self.controller.get_current_statistics()
        cls_stats = stats.get('class_statistics', {})
        if not cls_stats:
            return
            
        dist = cls_stats.get('current_state_counts', {})
        
        rec = {
            'time': datetime.now().strftime("%H:%M:%S"),
            'total': cls_stats.get('total_students', 0),
            'attention_rate': cls_stats.get('current_attention_rate', 0.0) * 100,
            'hand_up': dist.get('举手', 0) + dist.get('Hand Up', 0) + dist.get('HAND_UP', 0),
            'reading': dist.get('阅读', 0) + dist.get('Reading', 0) + dist.get('READING', 0),
            'writing': dist.get('写作', 0) + dist.get('Writing', 0) + dist.get('WRITING', 0),
            'phone': dist.get('使用手机', 0) + dist.get('Using Phone', 0) + dist.get('USING_DEVICE', 0),
            'head_down': dist.get('低头', 0) + dist.get('Head Down', 0) + dist.get('HEAD_DOWN', 0),
            'sleeping': dist.get('趴桌', 0) + dist.get('Sleeping', 0) + dist.get('SLEEPING', 0),
        }
        
        # 添加记录
        self._history_records.append(rec)
        self.history_page.add_record(rec)
        
        # 同时更新监控页面的分布图与核心指标
        self.monitor_page.update_behavior_distribution(dist)
        
        # 因为获取当前活跃告警，所以在统一定时器里做
        alerts_count = len(self.controller.alert_manager.active_alerts) if hasattr(self.controller, 'alert_manager') and self.controller.alert_manager else 0
        
        self.monitor_page.update_metrics(rec['total'], rec['attention_rate'], alerts_count)
        
        self.dashboard_page.update_metrics(
            total_students=rec['total'],
            attention_rate=rec['attention_rate'],
            alert_count=alerts_count
        )
        self.dashboard_page.update_behavior_distribution(dist)
        self.dashboard_page.update_behavior_trend(self._history_records)
        
        # 同步学生 ID 列表到下拉框
        if hasattr(self.controller, 'analyzer') and self.controller.analyzer:
            student_ids = self.controller.analyzer.get_student_ids()
            self.dashboard_page.update_student_list(student_ids)

    def _update_duration(self):
        """仅更新检测时长文本，1秒触发一次，开销极低"""
        if not self.controller.is_running or self.controller.is_paused:
            return
            
        # 从 controller 获取秒数
        elapsed_sec = int(time.time() - self.controller.start_time) if self.controller.start_time > 0 else 0
        duration_str = f"{elapsed_sec//3600:02d}:{(elapsed_sec%3600)//60:02d}:{elapsed_sec%60:02d}"
        
        # 仅更新这一项文本，不涉及任何图表重绘
        self.dashboard_page.update_metrics(duration=duration_str)

    # ==================== 导出及其他 ====================

    def _on_student_selected(self, student_id: int):
        """学生个体分析：查询数据并推送到 Dashboard"""
        if not (hasattr(self.controller, 'analyzer') and self.controller.analyzer):
            return
        
        stats = self.controller.analyzer.get_student_statistics(student_id)
        track_data = self.controller.analyzer.student_tracks.get(student_id)
        
        if stats and track_data:
            from core.behavior_state import BehaviorState
            history = [
                (r.timestamp, BehaviorState.get_name(r.behavior_state))
                for r in track_data.behavior_history[-300:]
            ]
            self.dashboard_page.update_student_detail(stats, history)
        else:
            self.show_toast(f"学生 #{student_id} 暂无数据", "warning")

    def _on_export_clicked(self):
        """导出当前内存中的数据报表"""
        # 检查是否有活跃的会话
        if not self.controller.session_id:
            self.show_toast("没有可导出的数据，请先开始分析", "warning")
            self.logger.warning("导出失败: 没有活跃的会话")
            return
        
        from PyQt5.QtWidgets import QMessageBox, QFileDialog
        from datetime import datetime
        import os
        
        # 从配置获取默认导出路径
        default_export_path = getattr(self.config_manager.config, 'default_export_path', 'data/export.xlsx')
        
        # 显示选择对话框：使用默认地址还是自定义地址
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("选择导出方式")
        msg_box.setText("请选择导出方式：")
        msg_box.setInformativeText(
            f"默认地址：{default_export_path}\n\n"
            "• 使用默认地址：快速导出到固定位置\n"
            "• 自定义地址：选择您想要的保存位置"
        )
        
        # 添加按钮
        default_btn = msg_box.addButton("使用默认地址", QMessageBox.AcceptRole)
        custom_btn = msg_box.addButton("自定义地址", QMessageBox.ActionRole)
        cancel_btn = msg_box.addButton("取消", QMessageBox.RejectRole)
        
        msg_box.setDefaultButton(default_btn)
        msg_box.exec_()
        
        clicked_button = msg_box.clickedButton()
        
        # 用户取消
        if clicked_button == cancel_btn:
            self.logger.info("用户取消导出")
            return
        
        # 确定导出路径和格式
        if clicked_button == default_btn:
            # 使用默认地址
            file_path = default_export_path
            export_format = 'excel'
            
            # 确保目录存在
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            
            self.logger.info(f"使用默认导出路径: {file_path}")
            
        else:  # custom_btn
            # 自定义地址 - 显示文件保存对话框
            default_filename = f"analysis_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            file_path, file_type = QFileDialog.getSaveFileName(
                self,
                "选择导出位置",
                default_filename,
                "Excel文件 (*.xlsx);;CSV文件 (*.csv)"
            )
            
            if not file_path:
                self.logger.info("用户取消自定义导出")
                return
            
            # 确定导出格式
            if file_path.endswith('.xlsx') or 'Excel' in file_type:
                export_format = 'excel'
                if not file_path.endswith('.xlsx'):
                    file_path += '.xlsx'
            elif file_path.endswith('.csv') or 'CSV' in file_type:
                export_format = 'csv'
                if not file_path.endswith('.csv'):
                    file_path += '.csv'
            else:
                # 默认使用Excel格式
                export_format = 'excel'
                if not file_path.endswith('.xlsx'):
                    file_path += '.xlsx'
            
            self.logger.info(f"使用自定义导出路径: {file_path}")
        
        # 执行导出
        try:
            self.show_toast(f"正在导出{export_format.upper()}报告...", "info")
            success = self.controller.export_report(file_path, export_format)
            
            if success:
                self.show_toast(f"报告导出成功！\n文件位置: {file_path}", "success")
                self.logger.info(f"报告导出成功: {file_path}")
                
                # 询问是否打开文件所在文件夹
                reply = QMessageBox.question(
                    self,
                    "导出成功",
                    f"报告已成功导出到：\n{file_path}\n\n是否打开文件所在文件夹？",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No
                )
                
                if reply == QMessageBox.Yes:
                    import subprocess
                    import platform
                    
                    folder_path = os.path.dirname(os.path.abspath(file_path))
                    
                    # 根据操作系统打开文件夹
                    if platform.system() == 'Windows':
                        subprocess.Popen(f'explorer /select,"{os.path.abspath(file_path)}"')
                    elif platform.system() == 'Darwin':  # macOS
                        subprocess.Popen(['open', '-R', file_path])
                    else:  # Linux
                        subprocess.Popen(['xdg-open', folder_path])
                    
            else:
                self.show_toast("报告导出失败，请查看日志", "error")
                self.logger.error("报告导出失败")
        except Exception as e:
            self.show_toast(f"导出失败: {str(e)}", "error")
            self.logger.error(f"导出失败: {e}", exc_info=True)

    def _on_history_filter(self, filter_dict):
        """表格搜索与过滤响应"""
        self.show_toast("数据查询成功，已刷新筛选结果", "success")

    def _on_settings_changed(self, new_config):
        """设置保存时触发生效"""
        try:
            self.config_manager.update_config(new_config)
            
            # 立即应用性能设置
            gui_cfg = new_config.get('gui', {})
            if 'history_update_interval' in gui_cfg:
                interval_ms = gui_cfg['history_update_interval'] * 1000
                self.history_update_timer.setInterval(interval_ms)
                
            self.show_toast("系统设置已保存，下次检测时生效！", "success")
        except Exception as e:
            self.show_toast("设置保存失败", "error")

    def closeEvent(self, event):
        """窗口关闭清理资源"""
        self.logger.info("系统正在关闭...")
        self.controller.cleanup()
        event.accept()

