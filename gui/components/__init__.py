# -*- coding: utf-8 -*-
"""
UI 组件包

提供 Chrome 风格设计的界面组件库。
"""

from .chrome_tab_bar import ChromeTabBar
from .chrome_toast import ChromeToast
from .chrome_monitor_page import ChromeMonitorPage
from .chrome_dashboard_page import ChromeDashboardPage
from .chrome_history_page import ChromeHistoryPage
from .chrome_settings_page import ChromeSettingsPage

__all__ = [
    'ChromeTabBar',
    'ChromeToast',
    'ChromeMonitorPage',
    'ChromeDashboardPage',
    'ChromeHistoryPage',
    'ChromeSettingsPage'
]
