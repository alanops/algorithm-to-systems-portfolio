import time
from typing import Optional, Callable, List, Union
from dataclasses import dataclass
from datetime import datetime
import threading
from queue import Queue, Empty

from .window import SlidingWindow, TimeWindow, CountWindow, LogEvent, WindowStats
from .parsers import parse_log_line, LogFormat
from .alerts import AlertManager, Alert


@dataclass
class AnalyzerConfig:
    """Configuration for LogAnalyzer"""
    window: SlidingWindow
    error_threshold: float = 0.05
    alert_cooldown: int = 300  # 5 minutes between alerts
    log_format: Optional[LogFormat] = None
    on_alert: Optional[Callable[[Alert], None]] = None
    buffer_size: int = 10000
    

class LogAnalyzer:
    """Main analyzer class that processes logs using sliding window"""
    
    def __init__(self, config: Union[AnalyzerConfig, dict]):
        if isinstance(config, dict):
            # Handle dictionary config
            window_config = config.get("window", {"type": "time", "duration": 60})
            if window_config["type"] == "time":
                window = TimeWindow(window_config["duration"])
            else:
                window = CountWindow(window_config["count"])
                
            self.config = AnalyzerConfig(
                window=window,
                error_threshold=config.get("error_threshold", 0.05),
                alert_cooldown=config.get("alert_cooldown", 300),
                log_format=LogFormat(config["log_format"]) if "log_format" in config else None,
                on_alert=config.get("on_alert"),
                buffer_size=config.get("buffer_size", 10000)
            )
        else:
            self.config = config
            
        self.window = self.config.window
        self.alert_manager = AlertManager(
            cooldown_seconds=self.config.alert_cooldown,
            on_alert=self.config.on_alert
        )
        
        # Threading for high-throughput processing
        self._processing_queue = Queue(maxsize=self.config.buffer_size)
        self._stop_event = threading.Event()
        self._processor_thread = None
        
        # Metrics
        self.processed_count = 0
        self.dropped_count = 0
        self.last_check_time = time.time()
        
    def start(self):
        """Start background processing thread"""
        if self._processor_thread and self._processor_thread.is_alive():
            return
            
        self._stop_event.clear()
        self._processor_thread = threading.Thread(target=self._process_loop)
        self._processor_thread.daemon = True
        self._processor_thread.start()
        
    def stop(self):
        """Stop background processing"""
        self._stop_event.set()
        if self._processor_thread:
            self._processor_thread.join(timeout=5)
            
    def process_line(self, line: str) -> Optional[LogEvent]:
        """Process a single log line"""
        parsed = parse_log_line(line, self.config.log_format)
        if not parsed:
            return None
            
        event = LogEvent.from_parsed(parsed, line)
        
        # Add to processing queue for async processing
        try:
            self._processing_queue.put_nowait(event)
        except:
            self.dropped_count += 1
            
        return event
        
    def process_file(self, file_path: str, follow: bool = False):
        """Process an entire log file"""
        self.start()
        
        with open(file_path, 'r') as f:
            if follow:
                # Tail mode - follow file for new lines
                f.seek(0, 2)  # Go to end of file
                while not self._stop_event.is_set():
                    line = f.readline()
                    if line:
                        self.process_line(line)
                    else:
                        time.sleep(0.1)
            else:
                # Process entire file
                for line in f:
                    if self._stop_event.is_set():
                        break
                    self.process_line(line)
                    
    def _process_loop(self):
        """Background processing loop"""
        while not self._stop_event.is_set():
            try:
                event = self._processing_queue.get(timeout=0.1)
                self._process_event(event)
            except Empty:
                continue
                
    def _process_event(self, event: LogEvent):
        """Process a single event through the window"""
        self.window.add_event(event)
        self.processed_count += 1
        
        # Check threshold periodically (not on every event for performance)
        current_time = time.time()
        if current_time - self.last_check_time >= 1:  # Check every second
            self.last_check_time = current_time
            self._check_threshold()
            
    def _check_threshold(self):
        """Check if error rate exceeds threshold"""
        stats = self.get_stats()
        
        if stats.error_rate > self.config.error_threshold:
            alert = Alert(
                message=f"Error rate {stats.error_rate:.2%} exceeds threshold {self.config.error_threshold:.2%}",
                error_rate=stats.error_rate,
                threshold=self.config.error_threshold,
                window_stats=stats.to_dict(),
                timestamp=datetime.now()
            )
            self.alert_manager.trigger(alert)
            
    def get_stats(self) -> WindowStats:
        """Get current window statistics"""
        return WindowStats(self.window)
        
    def get_metrics(self) -> dict:
        """Get analyzer metrics"""
        return {
            "processed_count": self.processed_count,
            "dropped_count": self.dropped_count,
            "queue_size": self._processing_queue.qsize(),
            "window_size": self.window.size,
            "error_rate": self.window.error_rate,
            "uptime_seconds": time.time() - (self.last_check_time - self.processed_count)
        }
        

class StreamingAnalyzer(LogAnalyzer):
    """Optimized analyzer for high-throughput streaming"""
    
    def __init__(self, config: Union[AnalyzerConfig, dict], num_workers: int = 4):
        super().__init__(config)
        self.num_workers = num_workers
        self._worker_threads = []
        
    def start(self):
        """Start multiple worker threads"""
        self._stop_event.clear()
        
        for i in range(self.num_workers):
            thread = threading.Thread(target=self._process_loop, name=f"Worker-{i}")
            thread.daemon = True
            thread.start()
            self._worker_threads.append(thread)
            
    def stop(self):
        """Stop all worker threads"""
        self._stop_event.set()
        for thread in self._worker_threads:
            thread.join(timeout=1)
        self._worker_threads.clear()