"""
依赖注入容器
实现服务注册、依赖解析和生命周期管理
"""

from typing import Dict, Any, TypeVar, Type, Callable, Optional, List
from abc import ABC, abstractmethod
import inspect
import threading
from dataclasses import dataclass
from enum import Enum

T = TypeVar('T')


class ServiceLifetime(Enum):
    """服务生命周期枚举"""
    SINGLETON = "singleton"
    TRANSIENT = "transient"
    SCOPED = "scoped"


@dataclass
class ServiceDescriptor:
    """服务描述符"""
    name: str
    service_type: Type
    implementation: Optional[Type] = None
    factory: Optional[Callable] = None
    instance: Optional[Any] = None
    lifetime: ServiceLifetime = ServiceLifetime.TRANSIENT
    dependencies: List[str] = None
    
    def __post_init__(self):
        if self.dependencies is None:
            self.dependencies = []


class CircularDependencyError(Exception):
    """循环依赖错误"""
    pass


class ServiceNotFoundError(Exception):
    """服务未找到错误"""
    pass


class ServiceContainer:
    """依赖注入容器"""
    
    def __init__(self):
        self._services: Dict[str, ServiceDescriptor] = {}
        self._singletons: Dict[str, Any] = {}
        self._scoped_instances: Dict[str, Any] = {}
        self._lock = threading.RLock()
        self._resolution_stack: List[str] = []
    
    def register_singleton(self, name: str, service_type: Type[T], 
                          implementation: Optional[Type[T]] = None) -> 'ServiceContainer':
        """注册单例服务
        
        Args:
            name: 服务名称
            service_type: 服务类型（接口）
            implementation: 具体实现类型，如果为None则使用service_type
            
        Returns:
            ServiceContainer: 返回自身以支持链式调用
        """
        with self._lock:
            impl = implementation or service_type
            dependencies = self._extract_dependencies(impl)
            
            descriptor = ServiceDescriptor(
                name=name,
                service_type=service_type,
                implementation=impl,
                lifetime=ServiceLifetime.SINGLETON,
                dependencies=dependencies
            )
            
            self._services[name] = descriptor
            return self
    
    def register_transient(self, name: str, service_type: Type[T],
                          implementation: Optional[Type[T]] = None) -> 'ServiceContainer':
        """注册瞬态服务
        
        Args:
            name: 服务名称
            service_type: 服务类型（接口）
            implementation: 具体实现类型，如果为None则使用service_type
            
        Returns:
            ServiceContainer: 返回自身以支持链式调用
        """
        with self._lock:
            impl = implementation or service_type
            dependencies = self._extract_dependencies(impl)
            
            descriptor = ServiceDescriptor(
                name=name,
                service_type=service_type,
                implementation=impl,
                lifetime=ServiceLifetime.TRANSIENT,
                dependencies=dependencies
            )
            
            self._services[name] = descriptor
            return self
    
    def register_factory(self, name: str, factory: Callable[[], T],
                        service_type: Optional[Type[T]] = None,
                        lifetime: ServiceLifetime = ServiceLifetime.TRANSIENT) -> 'ServiceContainer':
        """注册工厂方法
        
        Args:
            name: 服务名称
            factory: 工厂方法
            service_type: 服务类型
            lifetime: 服务生命周期
            
        Returns:
            ServiceContainer: 返回自身以支持链式调用
        """
        with self._lock:
            descriptor = ServiceDescriptor(
                name=name,
                service_type=service_type,
                factory=factory,
                lifetime=lifetime
            )
            
            self._services[name] = descriptor
            return self
    
    def register_instance(self, name: str, instance: T) -> 'ServiceContainer':
        """注册服务实例
        
        Args:
            name: 服务名称
            instance: 服务实例
            
        Returns:
            ServiceContainer: 返回自身以支持链式调用
        """
        with self._lock:
            descriptor = ServiceDescriptor(
                name=name,
                service_type=type(instance),
                instance=instance,
                lifetime=ServiceLifetime.SINGLETON
            )
            
            self._services[name] = descriptor
            self._singletons[name] = instance
            return self
    
    def get(self, name: str) -> Any:
        """获取服务实例
        
        Args:
            name: 服务名称
            
        Returns:
            Any: 服务实例
            
        Raises:
            ServiceNotFoundError: 服务未找到
            CircularDependencyError: 循环依赖
        """
        with self._lock:
            if name not in self._services:
                raise ServiceNotFoundError(f"Service '{name}' not found")
            
            # 检查循环依赖
            if name in self._resolution_stack:
                cycle = " -> ".join(self._resolution_stack + [name])
                raise CircularDependencyError(f"Circular dependency detected: {cycle}")
            
            descriptor = self._services[name]
            
            # 如果已有实例且是单例，直接返回
            if descriptor.lifetime == ServiceLifetime.SINGLETON:
                if name in self._singletons:
                    return self._singletons[name]
                if descriptor.instance is not None:
                    self._singletons[name] = descriptor.instance
                    return descriptor.instance
            
            # 创建新实例
            self._resolution_stack.append(name)
            try:
                instance = self._create_instance(descriptor)
                
                # 根据生命周期存储实例
                if descriptor.lifetime == ServiceLifetime.SINGLETON:
                    self._singletons[name] = instance
                elif descriptor.lifetime == ServiceLifetime.SCOPED:
                    self._scoped_instances[name] = instance
                
                return instance
            finally:
                self._resolution_stack.pop()
    
    def get_by_type(self, service_type: Type[T]) -> T:
        """根据类型获取服务实例
        
        Args:
            service_type: 服务类型
            
        Returns:
            T: 服务实例
            
        Raises:
            ServiceNotFoundError: 服务未找到
        """
        with self._lock:
            for name, descriptor in self._services.items():
                if descriptor.service_type == service_type:
                    return self.get(name)
            
            raise ServiceNotFoundError(f"Service of type '{service_type.__name__}' not found")
    
    def resolve_dependencies(self, cls: Type[T]) -> T:
        """自动解析依赖并创建实例
        
        Args:
            cls: 要创建的类
            
        Returns:
            T: 创建的实例
        """
        with self._lock:
            dependencies = self._extract_dependencies(cls)
            resolved_deps = {}
            
            for dep_name in dependencies:
                resolved_deps[dep_name] = self.get(dep_name)
            
            return cls(**resolved_deps)
    
    def clear_scoped(self) -> None:
        """清除作用域实例"""
        with self._lock:
            self._scoped_instances.clear()
    
    def is_registered(self, name: str) -> bool:
        """检查服务是否已注册
        
        Args:
            name: 服务名称
            
        Returns:
            bool: 是否已注册
        """
        with self._lock:
            return name in self._services
    
    def get_service_names(self) -> List[str]:
        """获取所有已注册的服务名称
        
        Returns:
            List[str]: 服务名称列表
        """
        with self._lock:
            return list(self._services.keys())
    
    def _create_instance(self, descriptor: ServiceDescriptor) -> Any:
        """创建服务实例
        
        Args:
            descriptor: 服务描述符
            
        Returns:
            Any: 创建的实例
        """
        if descriptor.factory:
            return descriptor.factory()
        
        if descriptor.implementation:
            # 解析构造函数依赖
            constructor_params = {}
            sig = inspect.signature(descriptor.implementation.__init__)
            
            for param_name, param in sig.parameters.items():
                if param_name == 'self':
                    continue
                
                # 尝试根据参数名获取服务
                if self.is_registered(param_name):
                    constructor_params[param_name] = self.get(param_name)
                # 尝试根据类型注解获取服务
                elif param.annotation != inspect.Parameter.empty:
                    try:
                        constructor_params[param_name] = self.get_by_type(param.annotation)
                    except ServiceNotFoundError:
                        # 如果有默认值，使用默认值
                        if param.default != inspect.Parameter.empty:
                            constructor_params[param_name] = param.default
                        else:
                            raise ServiceNotFoundError(
                                f"Cannot resolve dependency '{param_name}' for service '{descriptor.name}'"
                            )
            
            return descriptor.implementation(**constructor_params)
        
        raise ValueError(f"Cannot create instance for service '{descriptor.name}'")
    
    def _extract_dependencies(self, cls: Type) -> List[str]:
        """提取类的依赖项
        
        Args:
            cls: 要分析的类
            
        Returns:
            List[str]: 依赖项名称列表
        """
        dependencies = []
        
        try:
            sig = inspect.signature(cls.__init__)
            for param_name, param in sig.parameters.items():
                if param_name == 'self':
                    continue
                
                # 如果参数没有默认值，认为是依赖项
                if param.default == inspect.Parameter.empty:
                    dependencies.append(param_name)
        except (ValueError, TypeError):
            # 如果无法获取签名，返回空列表
            pass
        
        return dependencies