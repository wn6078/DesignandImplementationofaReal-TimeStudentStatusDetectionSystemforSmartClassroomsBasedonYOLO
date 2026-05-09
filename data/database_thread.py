# -*- coding: utf-8 -*-
"""
数据库线程模块

提供专门的数据库操作线程，支持批量数据队列处理和异步数据库操作。
实现需求 2.1, 2.2, 2.3 的数据库性能优化。
"""

import time
from queue import Queue, Empty
from typing import Dict, List, Any, Optional
from PyQt5.QtCore import QThread, pyqtSignal
from data.batch_database_operator import BatchDatabaseOperator
from utils.exceptions import DatabaseError
from utils.log_manager import LogManager


class DatabaseThread(QThread):
    """
    数据库操作线程
    
    专门处理数据库操作的后台线程，支持批量数据队列处理。
    将数据库操作从主线程分离，提升系统响应性。
    
    需求映射:
    - 需求 2.1: 使用批量插入操作
    - 需求 2.2: 使用executemany方法而非多次execute
    - 需求 2.3: 在单个事务中完成所有插入
    
    Signals:
        batch_inserted: 批量插入完成信号 (int: 插入数量)
        error_occurred: 数据库错误信号 (str: 错误信息)
        performance_updated: 性能统计更新信号 (dict: 性能数据)
        queue_size_changed: 队列大小变化信号 (int: 队列大小)
    
    Attributes:
        db_path: 数据库文件路径
        batch_operator: 批量数据库操作器
        batch_queue: 批量数据队列
        is_running: 线程运行状态
        batch_size: 批量处理大小
        flush_interval: 刷新间隔（秒）
        logger: 日志记录器
    """
    
    # 信号定义
    batch_inserted = pyqtSignal(int)  # 批量插入完成信号
    error_occurred = pyqtSignal(str)  # 数据库错误信号
    performance_updated = pyqtSignal(dict)  # 性能统计更新信号
    queue_size_changed = pyqtSignal(int)  # 队列大小变化信号
    
    def __init__(self, db_path: str, batch_size: int = 100, flush_interval: float = 1.0):
        """
        初始化数据库线程
        
        Args:
            db_path: 数据库文件路径
            batch_size: 批量处理大小，默认100
            flush_interval: 刷新间隔（秒），默认1.0秒
        """
        super().__init__()
        
        self.db_path = db_path
        self.batch_size = batch_size
        self.flush_interval = flush_interval
        self.is_running = False
        
        # 初始化批量数据库操作器
        self.batch_operator = BatchDatabaseOperator(
            db_path=db_path,
            batch_size=batch_size
        )
        
        # 初始化队列
        self.batch_queue = Queue()
        
        # 日志记录器
        self.logger = LogManager.setup_logger(
            'DatabaseThread',
            'logs/persistence.log'
        )
        
        # 数据缓冲区
        self._behavior_records_buffer: List[Dict[str, Any]] = []
        self._detection_results_buffer: List[Dict[str, Any]] = []
        self._last_flush_time = time.time()
    
    def add_behavior_records(self, records: List[Dict[str, Any]]) -> None:
        """
        添加行为记录到队列
        
        Args:
            records: 行为记录列表
        """
        if not records:
            return
        
        batch_data = {
            'type': 'behavior_records',
            'data': records,
            'timestamp': time.time()
        }
        
        self.batch_queue.put(batch_data)
        self.queue_size_changed.emit(self.batch_queue.qsize())
        
        self.logger.debug(f"添加 {len(records)} 条行为记录到队列")
    
    def add_detection_results(self, detections: List[Dict[str, Any]]) -> None:
        """
        添加检测结果到队列
        
        Args:
            detections: 检测结果列表
        """
        if not detections:
            return
        
        batch_data = {
            'type': 'detection_results',
            'data': detections,
            'timestamp': time.time()
        }
        
        self.batch_queue.put(batch_data)
        self.queue_size_changed.emit(self.batch_queue.qsize())
        
        self.logger.debug(f"添加 {len(detections)} 条检测结果到队列")
    
    def add_batch_data(self, data_type: str, data: List[Dict[str, Any]]) -> None:
        """
        添加批量数据到队列
        
        Args:
            data_type: 数据类型 ('behavior_records', 'detection_results', 'custom')
            data: 数据列表
        """
        if not data:
            return
        
        batch_data = {
            'type': data_type,
            'data': data,
            'timestamp': time.time()
        }
        
        self.batch_queue.put(batch_data)
        self.queue_size_changed.emit(self.batch_queue.qsize())
        
        self.logger.debug(f"添加 {len(data)} 条 {data_type} 数据到队列")
    
    def run(self) -> None:
        """
        线程主循环
        
        处理队列中的批量数据，定期刷新缓冲区。
        """
        self.is_running = True
        self.logger.info("数据库线程启动")
        
        try:
            # 连接数据库
            self.batch_operator.connect()
            
            # 创建必要的数据库表
            self._ensure_tables_exist()
            
            while self.is_running:
                try:
                    # 处理队列中的数据
                    self._process_queue_data()
                    
                    # 检查是否需要刷新缓冲区
                    current_time = time.time()
                    if (current_time - self._last_flush_time) >= self.flush_interval:
                        self._flush_buffers()
                        self._last_flush_time = current_time
                    
                    # 发送性能统计更新
                    self._emit_performance_stats()
                    
                    # 短暂休眠以避免过度占用CPU
                    self.msleep(10)  # 10毫秒
                    
                except Exception as e:
                    error_msg = f"数据库线程处理错误: {str(e)}"
                    self.logger.error(error_msg)
                    self.error_occurred.emit(error_msg)
                    
                    # 短暂休眠后继续
                    self.msleep(100)
            
        except Exception as e:
            error_msg = f"数据库线程启动失败: {str(e)}"
            self.logger.error(error_msg)
            self.error_occurred.emit(error_msg)
        
        finally:
            # 清理资源
            self._cleanup()
            self.logger.info("数据库线程已停止")
    
    def stop_processing(self) -> None:
        """
        停止数据库线程处理
        
        设置停止标志，线程将在下一次循环时退出。
        """
        self.is_running = False
        self.logger.info("数据库线程停止信号已发送")
    
    def flush_all_data(self) -> None:
        """
        立即刷新所有缓冲区数据
        
        强制将所有缓冲区中的数据写入数据库。
        """
        try:
            self._flush_buffers()
            self.logger.info("所有缓冲区数据已刷新")
        except Exception as e:
            error_msg = f"刷新缓冲区失败: {str(e)}"
            self.logger.error(error_msg)
            self.error_occurred.emit(error_msg)
    
    def get_queue_size(self) -> int:
        """
        获取当前队列大小
        
        Returns:
            队列中待处理的批次数量
        """
        return self.batch_queue.qsize()
    
    def get_buffer_sizes(self) -> Dict[str, int]:
        """
        获取缓冲区大小信息
        
        Returns:
            各缓冲区的大小字典
        """
        return {
            'behavior_records': len(self._behavior_records_buffer),
            'detection_results': len(self._detection_results_buffer),
            'queue_size': self.batch_queue.qsize()
        }
    
    def _process_queue_data(self) -> None:
        """
        处理队列中的数据
        
        从队列中取出数据并添加到相应的缓冲区。
        """
        try:
            # 非阻塞方式获取队列数据
            batch_data = self.batch_queue.get_nowait()
            
            data_type = batch_data['type']
            data = batch_data['data']
            
            # 根据数据类型添加到相应缓冲区
            if data_type == 'behavior_records':
                self._behavior_records_buffer.extend(data)
            elif data_type == 'detection_results':
                self._detection_results_buffer.extend(data)
            else:
                # 处理自定义数据类型
                self._process_custom_data(data_type, data)
            
            # 更新队列大小信号
            self.queue_size_changed.emit(self.batch_queue.qsize())
            
            # 检查缓冲区是否需要刷新
            if (len(self._behavior_records_buffer) >= self.batch_size or
                len(self._detection_results_buffer) >= self.batch_size):
                self._flush_buffers()
            
        except Empty:
            # 队列为空，正常情况
            pass
        except Exception as e:
            error_msg = f"处理队列数据失败: {str(e)}"
            self.logger.error(error_msg)
            self.error_occurred.emit(error_msg)
    
    def _flush_buffers(self) -> None:
        """
        刷新所有缓冲区
        
        将缓冲区中的数据批量写入数据库。
        """
        total_inserted = 0
        
        try:
            # 刷新行为记录缓冲区
            if self._behavior_records_buffer:
                count = self.batch_operator.batch_insert_behavior_records(
                    self._behavior_records_buffer
                )
                total_inserted += count
                self._behavior_records_buffer.clear()
                self.logger.debug(f"刷新行为记录缓冲区，插入 {count} 条记录")
            
            # 刷新检测结果缓冲区
            if self._detection_results_buffer:
                count = self.batch_operator.batch_insert_detections(
                    self._detection_results_buffer
                )
                total_inserted += count
                self._detection_results_buffer.clear()
                self.logger.debug(f"刷新检测结果缓冲区，插入 {count} 条记录")
            
            # 发送批量插入完成信号
            if total_inserted > 0:
                self.batch_inserted.emit(total_inserted)
            
        except DatabaseError as e:
            error_msg = f"刷新缓冲区失败: {str(e)}"
            self.logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            
            # 清空缓冲区以避免重复错误
            self._behavior_records_buffer.clear()
            self._detection_results_buffer.clear()
    
    def _process_custom_data(self, data_type: str, data: List[Dict[str, Any]]) -> None:
        """
        处理自定义数据类型
        
        Args:
            data_type: 数据类型
            data: 数据列表
        """
        self.logger.warning(f"未知的数据类型: {data_type}，跳过处理")
    
    def _emit_performance_stats(self) -> None:
        """
        发送性能统计更新信号
        
        定期发送性能统计信息给UI线程。
        """
        try:
            stats = self.batch_operator.get_performance_stats()
            # 添加缓冲区信息
            stats.update(self.get_buffer_sizes())
            self.performance_updated.emit(stats)
        except Exception as e:
            self.logger.error(f"获取性能统计失败: {str(e)}")
    
    def _cleanup(self) -> None:
        """
        清理资源
        
        线程结束时清理所有资源。
        """
        try:
            # 刷新剩余数据
            self._flush_buffers()
            
            # 关闭数据库连接
            self.batch_operator.close()
            
            # 清空队列
            while not self.batch_queue.empty():
                try:
                    self.batch_queue.get_nowait()
                except Empty:
                    break
            
            self.logger.info("数据库线程资源清理完成")
            
        except Exception as e:
            self.logger.error(f"清理资源时发生错误: {str(e)}")
    
    def _ensure_tables_exist(self) -> None:
        """
        确保必要的数据库表存在
        """
        try:
            with self.batch_operator.transaction() as cursor:
                # 创建行为记录表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS behavior_records (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id TEXT,
                        track_id INTEGER,
                        timestamp REAL,
                        frame_id INTEGER,
                        behavior_state INTEGER,
                        bbox_x1 REAL,
                        bbox_y1 REAL,
                        bbox_x2 REAL,
                        bbox_y2 REAL
                    )
                """)
                
                self.logger.info("数据库表结构确认完成")
                
        except Exception as e:
            self.logger.error(f"创建数据库表失败: {str(e)}")


class DatabaseThreadManager:
    """
    数据库线程管理器
    
    管理数据库线程的生命周期，提供简化的接口。
    """
    
    def __init__(self, db_path: str, batch_size: int = 100, flush_interval: float = 1.0):
        """
        初始化数据库线程管理器
        
        Args:
            db_path: 数据库文件路径
            batch_size: 批量处理大小
            flush_interval: 刷新间隔（秒）
        """
        self.db_path = db_path
        self.batch_size = batch_size
        self.flush_interval = flush_interval
        self.thread: Optional[DatabaseThread] = None
        self.logger = LogManager.setup_logger(
            'DatabaseThreadManager',
            'logs/persistence.log'
        )
    
    def start_thread(self) -> DatabaseThread:
        """
        启动数据库线程
        
        Returns:
            数据库线程实例
        """
        if self.thread and self.thread.isRunning():
            self.logger.warning("数据库线程已在运行")
            return self.thread
        
        self.thread = DatabaseThread(
            db_path=self.db_path,
            batch_size=self.batch_size,
            flush_interval=self.flush_interval
        )
        
        self.thread.start()
        self.logger.info("数据库线程已启动")
        
        return self.thread
    
    def stop_thread(self, timeout: int = 5000) -> bool:
        """
        停止数据库线程
        
        Args:
            timeout: 等待超时时间（毫秒）
        
        Returns:
            是否成功停止
        """
        if not self.thread or not self.thread.isRunning():
            return True
        
        self.thread.stop_processing()
        
        if self.thread.wait(timeout):
            self.logger.info("数据库线程已停止")
            return True
        else:
            self.logger.warning(f"数据库线程停止超时（{timeout}ms）")
            self.thread.terminate()
            return False
    
    def get_thread(self) -> Optional[DatabaseThread]:
        """
        获取数据库线程实例
        
        Returns:
            数据库线程实例，如果未启动则返回None
        """
        return self.thread
    
    def is_running(self) -> bool:
        """
        检查数据库线程是否在运行
        
        Returns:
            线程是否在运行
        """
        return self.thread is not None and self.thread.isRunning()