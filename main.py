"""
课堂学生行为分析系统 - 主程序入口

本模块是系统的主入口点，负责：
1. 加载配置文件
2. 初始化日志系统
3. 创建并启动PyQt5应用程序
4. 处理启动异常
"""

import sys
import logging
from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import Qt

from utils.config_manager import ConfigManager
from utils.log_manager import LogManager
from utils.exceptions import AnalysisSystemException
from gui.main_window import MainWindow
from gui.themes.theme_manager import ThemeManager


def main():
    """主函数 - 程序入口点"""
    
    config_manager = None
    logger = None
    
    try:
        # 1. 加载配置文件
        config_manager = ConfigManager("config.yaml")
        config = config_manager.load_config()
        
        # 2. 初始化日志系统
        log_file = config.get('system.log_file', 'logs/app.log')
        log_level_str = config.get('system.log_level', 'INFO')
        log_level = getattr(logging, log_level_str.upper(), logging.INFO)
        
        logger = LogManager.setup_logger('main', log_file, log_level)
        
        # 3. 记录启动日志
        app_name = config.get('system.app_name', '课堂学生行为分析系统')
        version = config.get('system.version', '1.0.0')
        logger.info("=" * 60)
        logger.info(f"{app_name} v{version} 启动中...")
        logger.info("=" * 60)
        logger.info(f"配置文件已加载: config.yaml")
        logger.info(f"日志级别: {log_level_str}")
        logger.info(f"日志文件: {log_file}")
        
        # 4. 创建 QApplication 实例
        app = QApplication(sys.argv)
        
        # 5. 设置高DPI支持
        # 注意：在Qt 5.6+中，高DPI支持需要在创建QApplication之前设置
        # 但为了兼容性，我们在这里也设置一次
        app.setAttribute(Qt.AA_EnableHighDpiScaling, True)
        app.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
        
        logger.info("QApplication 已创建，高DPI支持已启用")
        
        # 6. 初始化并应用主题
        try:
            theme_manager = ThemeManager()
            
            # 支持新旧两种配置格式
            theme_config = config.get('gui.theme', {})
            if isinstance(theme_config, dict):
                default_theme = theme_config.get('default_theme', 'elegant_light')
            else:
                # 向后兼容：如果theme是字符串，直接使用
                default_theme = theme_config if theme_config else 'elegant_light'
            
            logger.info(f"正在加载主题: {default_theme}")
            
            if theme_manager.load_theme(default_theme):
                logger.info(f"主题 '{default_theme}' 应用成功")
            else:
                logger.warning(f"主题 '{default_theme}' 加载失败，使用默认样式")
                
        except Exception as e:
            logger.error(f"主题加载过程中发生错误: {str(e)}", exc_info=True)
            logger.warning("将使用Qt默认样式继续运行")
        
        # 7. 创建并显示主窗口
        main_window = MainWindow(config)
        main_window.show()
        
        logger.info("主窗口已显示")
        logger.info("系统启动成功！")
        
        # 8. 进入事件循环
        exit_code = app.exec_()
        
        logger.info(f"应用程序退出，退出码: {exit_code}")
        return exit_code
        
    except AnalysisSystemException as e:
        # 处理系统自定义异常
        error_msg = f"系统异常: {str(e)}"
        if logger:
            logger.error(error_msg, exc_info=True)
        else:
            print(f"ERROR: {error_msg}")
        
        # 显示错误对话框
        try:
            app = QApplication.instance()
            if app is None:
                app = QApplication(sys.argv)
            QMessageBox.critical(None, "系统错误", error_msg)
        except:
            pass
        
        return 1
        
    except Exception as e:
        # 处理未预期的异常
        error_msg = f"未预期的错误: {str(e)}"
        if logger:
            logger.critical(error_msg, exc_info=True)
        else:
            print(f"CRITICAL: {error_msg}")
        
        # 显示错误对话框
        try:
            app = QApplication.instance()
            if app is None:
                app = QApplication(sys.argv)
            QMessageBox.critical(None, "严重错误", f"程序启动失败：\n{error_msg}")
        except:
            pass
        
        return 1


if __name__ == "__main__":
    # 在创建QApplication之前设置高DPI支持（Qt 5.6+）
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    
    sys.exit(main())
