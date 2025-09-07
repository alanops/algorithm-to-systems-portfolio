from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta
import time
from typing import Optional, List, Callable, Any


@dataclass
class LogEvent:
    timestamp: float
    raw_line: str
    status_code: Optional[int] = None
    is_error: bool = False
    method: Optional[str] = None
    path: Optional[str] = None
    
    @classmethod
    def from_parsed(cls, parsed_data: dict, raw_line: str) -> "LogEvent":
        return cls(
            timestamp=parsed_data.get("timestamp", time.time()),
            raw_line=raw_line,
            status_code=parsed_data.get("status_code"),
            is_error=parsed_data.get("status_code", 200) >= 400,
            method=parsed_data.get("method"),
            path=parsed_data.get("path")
        )


class SlidingWindow(ABC):
    """Abstract base class for sliding window implementations"""
    
    def __init__(self):
        self.events = deque()
        self._error_count = 0
        self._total_count = 0
        
    @abstractmethod
    def add_event(self, event: LogEvent) -> None:
        """Add an event to the window"""
        pass
        
    @abstractmethod
    def _cleanup_window(self) -> None:
        """Remove events outside the window"""
        pass
        
    @property
    def error_rate(self) -> float:
        """Calculate current error rate"""
        if self._total_count == 0:
            return 0.0
        return self._error_count / self._total_count
        
    @property
    def size(self) -> int:
        """Current window size"""
        return len(self.events)
        
    def get_events(self) -> List[LogEvent]:
        """Get all events in current window"""
        return list(self.events)


class TimeWindow(SlidingWindow):
    """Time-based sliding window (e.g., last 60 seconds)"""
    
    def __init__(self, seconds: int):
        super().__init__()
        self.duration_seconds = seconds
        
    def add_event(self, event: LogEvent) -> None:
        self._cleanup_window()
        self.events.append(event)
        self._total_count += 1
        if event.is_error:
            self._error_count += 1
            
    def _cleanup_window(self) -> None:
        current_time = time.time()
        cutoff_time = current_time - self.duration_seconds
        
        while self.events and self.events[0].timestamp < cutoff_time:
            removed = self.events.popleft()
            self._total_count -= 1
            if removed.is_error:
                self._error_count -= 1
                
    def __repr__(self):
        return f"TimeWindow(duration={self.duration_seconds}s, size={self.size})"


class CountWindow(SlidingWindow):
    """Count-based sliding window (e.g., last 1000 requests)"""
    
    def __init__(self, max_count: int):
        super().__init__()
        self.max_count = max_count
        
    def add_event(self, event: LogEvent) -> None:
        self.events.append(event)
        self._total_count += 1
        if event.is_error:
            self._error_count += 1
            
        self._cleanup_window()
            
    def _cleanup_window(self) -> None:
        while len(self.events) > self.max_count:
            removed = self.events.popleft()
            self._total_count -= 1
            if removed.is_error:
                self._error_count -= 1
                
    def __repr__(self):
        return f"CountWindow(max_count={self.max_count}, size={self.size})"


class WindowStats:
    """Statistics for the current window"""
    
    def __init__(self, window: SlidingWindow):
        self.window = window
        
    @property
    def error_rate(self) -> float:
        return self.window.error_rate
        
    @property
    def total_requests(self) -> int:
        return self.window._total_count
        
    @property
    def error_count(self) -> int:
        return self.window._error_count
        
    @property
    def success_count(self) -> int:
        return self.total_requests - self.error_count
        
    def status_code_distribution(self) -> dict:
        """Get distribution of status codes"""
        distribution = {}
        for event in self.window.get_events():
            if event.status_code:
                distribution[event.status_code] = distribution.get(event.status_code, 0) + 1
        return distribution
        
    def top_error_paths(self, n: int = 10) -> List[tuple]:
        """Get top N paths with errors"""
        path_errors = {}
        for event in self.window.get_events():
            if event.is_error and event.path:
                path_errors[event.path] = path_errors.get(event.path, 0) + 1
        return sorted(path_errors.items(), key=lambda x: x[1], reverse=True)[:n]
        
    def to_dict(self) -> dict:
        """Export stats as dictionary"""
        return {
            "error_rate": self.error_rate,
            "total_requests": self.total_requests,
            "error_count": self.error_count,
            "success_count": self.success_count,
            "status_distribution": self.status_code_distribution(),
            "top_error_paths": self.top_error_paths(),
            "window_size": self.window.size,
            "timestamp": datetime.now().isoformat()
        }