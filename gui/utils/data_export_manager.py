"""
数据导出管理器

提供数据导出功能，支持CSV和Excel格式。
用于DashboardPage的数据导出功能。

作者: 开发团队
日期: 2026年3月5日
"""

import logging
from typing import Dict, List, Optional
import pandas as pd

# 配置日志
logger = logging.getLogger(__name__)


class DataExportManager:
    """数据导出管理器
    
    提供静态方法用于导出数据到CSV和Excel格式。
    支持单表导出和多表导出（Excel多sheet）。
    """
    
    @staticmethod
    def export_to_csv(data: List[Dict], file_path: str) -> bool:
        """导出数据到CSV文件
        
        Args:
            data: 数据列表，每个元素是一个字典
            file_path: 目标文件路径
            
        Returns:
            bool: 导出是否成功
            
        Example:
            >>> data = [
            ...     {'name': '张三', 'score': 95},
            ...     {'name': '李四', 'score': 88}
            ... ]
            >>> DataExportManager.export_to_csv(data, 'scores.csv')
            True
        """
        try:
            if not data:
                logger.warning("导出数据为空")
                return False
                
            df = pd.DataFrame(data)
            df.to_csv(file_path, index=False, encoding='utf-8-sig')
            logger.info(f"成功导出CSV文件: {file_path}, 共{len(data)}条记录")
            return True
            
        except Exception as e:
            logger.error(f"导出CSV失败: {str(e)}", exc_info=True)
            return False
    
    @staticmethod
    def export_to_excel(data: List[Dict], file_path: str) -> bool:
        """导出数据到Excel文件
        
        Args:
            data: 数据列表，每个元素是一个字典
            file_path: 目标文件路径
            
        Returns:
            bool: 导出是否成功
            
        Example:
            >>> data = [
            ...     {'name': '张三', 'score': 95},
            ...     {'name': '李四', 'score': 88}
            ... ]
            >>> DataExportManager.export_to_excel(data, 'scores.xlsx')
            True
        """
        try:
            if not data:
                logger.warning("导出数据为空")
                return False
                
            df = pd.DataFrame(data)
            df.to_excel(file_path, index=False, engine='openpyxl')
            logger.info(f"成功导出Excel文件: {file_path}, 共{len(data)}条记录")
            return True
            
        except ImportError:
            logger.error("缺少openpyxl依赖，无法导出Excel文件。请安装: pip install openpyxl")
            return False
        except Exception as e:
            logger.error(f"导出Excel失败: {str(e)}", exc_info=True)
            return False
    
    @staticmethod
    def export_dashboard_data(
        stats: Dict,
        behavior_data: Dict[str, int],
        trend_data: Dict,
        file_path: str,
        format: str = 'excel'
    ) -> bool:
        """导出Dashboard页面的完整数据
        
        将统计摘要、行为分布和趋势数据导出到文件。
        Excel格式会创建多个sheet，CSV格式只导出统计摘要。
        
        Args:
            stats: 统计数据字典，如 {'平均专注率': 78.5, '最高专注率': 95.2}
            behavior_data: 行为分布数据，如 {'专注': 45, '低头': 20}
            trend_data: 趋势数据，包含'timestamps'和'values'键
            file_path: 目标文件路径
            format: 导出格式，'csv' 或 'excel'
            
        Returns:
            bool: 导出是否成功
            
        Example:
            >>> stats = {'平均专注率': 78.5, '最高专注率': 95.2}
            >>> behavior_data = {'专注': 45, '低头': 20, '使用手机': 15}
            >>> trend_data = {
            ...     'timestamps': ['09:00', '09:30', '10:00'],
            ...     'values': [75.5, 78.2, 82.1]
            ... }
            >>> DataExportManager.export_dashboard_data(
            ...     stats, behavior_data, trend_data, 'dashboard.xlsx'
            ... )
            True
        """
        try:
            # 验证输入数据
            if not stats or not behavior_data or not trend_data:
                logger.warning("导出数据不完整")
                return False
            
            if 'timestamps' not in trend_data or 'values' not in trend_data:
                logger.error("趋势数据格式错误，缺少timestamps或values")
                return False
            
            # 组织数据
            export_data = {
                '统计摘要': [stats],
                '行为分布': [{'行为': k, '数量': v} for k, v in behavior_data.items()],
                '趋势数据': [
                    {'时间': t, '专注率': v}
                    for t, v in zip(trend_data['timestamps'], trend_data['values'])
                ]
            }
            
            if format.lower() == 'excel':
                # Excel多sheet导出
                try:
                    with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
                        for sheet_name, data in export_data.items():
                            df = pd.DataFrame(data)
                            df.to_excel(writer, sheet_name=sheet_name, index=False)
                    
                    logger.info(f"成功导出Dashboard数据到Excel: {file_path}")
                    return True
                    
                except ImportError:
                    logger.error("缺少openpyxl依赖，无法导出Excel文件。请安装: pip install openpyxl")
                    return False
                    
            elif format.lower() == 'csv':
                # CSV只导出统计摘要（CSV不支持多表）
                df = pd.DataFrame(export_data['统计摘要'])
                df.to_csv(file_path, index=False, encoding='utf-8-sig')
                logger.info(f"成功导出Dashboard数据到CSV: {file_path}")
                logger.warning("CSV格式只导出了统计摘要，完整数据请使用Excel格式")
                return True
                
            else:
                logger.error(f"不支持的导出格式: {format}")
                return False
                
        except Exception as e:
            logger.error(f"导出Dashboard数据失败: {str(e)}", exc_info=True)
            return False
