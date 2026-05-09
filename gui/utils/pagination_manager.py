"""
分页管理器

管理HistoryPage的分页逻辑，支持页面切换和记录范围计算。
"""

from typing import Tuple


class PaginationManager:
    """分页管理器
    
    负责管理分页逻辑，包括：
    - 计算总页数
    - 获取当前页的记录范围
    - 页面切换（上一页/下一页/跳转）
    """
    
    def __init__(self, page_size: int = 20):
        """初始化分页管理器
        
        Args:
            page_size: 每页记录数，默认20条
        """
        self._current_page = 1
        self._total_pages = 1
        self._page_size = page_size
        self._total_records = 0
        
    def set_total_records(self, total: int):
        """设置总记录数
        
        根据总记录数计算总页数。
        
        Args:
            total: 总记录数
        """
        self._total_records = max(0, total)  # 确保非负
        if self._total_records == 0:
            self._total_pages = 1
        else:
            self._total_pages = (self._total_records + self._page_size - 1) // self._page_size
        
        # 如果当前页超出范围，重置到第一页
        if self._current_page > self._total_pages:
            self._current_page = 1
            
    def get_page_range(self, page: int = None) -> Tuple[int, int]:
        """获取指定页的记录范围
        
        Args:
            page: 页码（从1开始），如果为None则使用当前页
            
        Returns:
            (start, end): 记录范围，start为起始索引（从0开始），end为结束索引（不包含）
            
        Examples:
            >>> pm = PaginationManager(page_size=20)
            >>> pm.set_total_records(50)
            >>> pm.get_page_range(1)
            (0, 20)
            >>> pm.get_page_range(2)
            (20, 40)
            >>> pm.get_page_range(3)
            (40, 50)
        """
        if page is None:
            page = self._current_page
            
        # 确保页码在有效范围内
        page = max(1, min(page, self._total_pages))
        
        start = (page - 1) * self._page_size
        end = min(start + self._page_size, self._total_records)
        return start, end
        
    def next_page(self) -> bool:
        """切换到下一页
        
        Returns:
            是否成功切换（如果已经是最后一页则返回False）
        """
        if self._current_page < self._total_pages:
            self._current_page += 1
            return True
        return False
        
    def prev_page(self) -> bool:
        """切换到上一页
        
        Returns:
            是否成功切换（如果已经是第一页则返回False）
        """
        if self._current_page > 1:
            self._current_page -= 1
            return True
        return False
        
    def goto_page(self, page: int) -> bool:
        """跳转到指定页
        
        Args:
            page: 目标页码（从1开始）
            
        Returns:
            是否成功跳转（页码在有效范围内）
        """
        if 1 <= page <= self._total_pages:
            self._current_page = page
            return True
        return False
        
    def get_current_page(self) -> int:
        """获取当前页码
        
        Returns:
            当前页码（从1开始）
        """
        return self._current_page
        
    def get_total_pages(self) -> int:
        """获取总页数
        
        Returns:
            总页数
        """
        return self._total_pages
        
    def get_page_size(self) -> int:
        """获取每页记录数
        
        Returns:
            每页记录数
        """
        return self._page_size
        
    def get_total_records(self) -> int:
        """获取总记录数
        
        Returns:
            总记录数
        """
        return self._total_records
        
    def is_first_page(self) -> bool:
        """判断是否是第一页
        
        Returns:
            是否是第一页
        """
        return self._current_page == 1
        
    def is_last_page(self) -> bool:
        """判断是否是最后一页
        
        Returns:
            是否是最后一页
        """
        return self._current_page >= self._total_pages
