import pytest
import time
from datetime import datetime

from log_analyzer.window import TimeWindow, CountWindow, LogEvent, WindowStats


class TestTimeWindow:
    def test_empty_window(self):
        window = TimeWindow(60)
        assert window.size == 0
        assert window.error_rate == 0.0
        
    def test_add_events(self):
        window = TimeWindow(60)
        
        # Add successful event
        event1 = LogEvent(timestamp=time.time(), raw_line="test", status_code=200, is_error=False)
        window.add_event(event1)
        
        assert window.size == 1
        assert window.error_rate == 0.0
        
        # Add error event
        event2 = LogEvent(timestamp=time.time(), raw_line="error", status_code=500, is_error=True)
        window.add_event(event2)
        
        assert window.size == 2
        assert window.error_rate == 0.5
        
    def test_window_cleanup(self):
        window = TimeWindow(1)  # 1 second window
        
        # Add old event
        old_time = time.time() - 2  # 2 seconds ago
        old_event = LogEvent(timestamp=old_time, raw_line="old", is_error=True)
        window.add_event(old_event)
        
        # Initially should be empty due to cleanup
        assert window.size == 0
        assert window.error_rate == 0.0
        
        # Add current event
        current_event = LogEvent(timestamp=time.time(), raw_line="current", is_error=False)
        window.add_event(current_event)
        
        assert window.size == 1
        assert window.error_rate == 0.0
        
    def test_sliding_behavior(self):
        window = TimeWindow(2)  # 2 second window
        
        # Add events over time
        for i in range(5):
            event = LogEvent(
                timestamp=time.time(),
                raw_line=f"event{i}",
                is_error=(i % 2 == 0)  # Even numbers are errors
            )
            window.add_event(event)
            time.sleep(0.5)
            
        # Should only have events from last 2 seconds (approximately 4-5 events)
        assert 3 <= window.size <= 5
        
        
class TestCountWindow:
    def test_fixed_size(self):
        window = CountWindow(3)
        
        # Add 5 events
        for i in range(5):
            event = LogEvent(
                timestamp=time.time(),
                raw_line=f"event{i}",
                is_error=(i >= 3)  # Last 2 are errors
            )
            window.add_event(event)
            
        # Should only keep last 3
        assert window.size == 3
        assert window.error_rate == 2/3  # Events 3 and 4 are errors
        
    def test_error_rate_calculation(self):
        window = CountWindow(10)
        
        # Add 10 events: 3 errors, 7 success
        for i in range(10):
            event = LogEvent(
                timestamp=time.time(),
                raw_line=f"event{i}",
                status_code=500 if i < 3 else 200,
                is_error=(i < 3)
            )
            window.add_event(event)
            
        assert window.size == 10
        assert window.error_rate == 0.3
        

class TestLogEvent:
    def test_from_parsed(self):
        parsed = {
            "timestamp": 1234567890.0,
            "status_code": 404,
            "method": "GET",
            "path": "/api/users"
        }
        
        event = LogEvent.from_parsed(parsed, "raw log line")
        
        assert event.timestamp == 1234567890.0
        assert event.status_code == 404
        assert event.is_error is True
        assert event.method == "GET"
        assert event.path == "/api/users"
        assert event.raw_line == "raw log line"
        
    def test_error_detection(self):
        # 2xx and 3xx are not errors
        for status in [200, 201, 301, 302]:
            parsed = {"status_code": status}
            event = LogEvent.from_parsed(parsed, "")
            assert event.is_error is False
            
        # 4xx and 5xx are errors
        for status in [400, 404, 500, 503]:
            parsed = {"status_code": status}
            event = LogEvent.from_parsed(parsed, "")
            assert event.is_error is True
            

class TestWindowStats:
    def test_stats_calculation(self):
        window = CountWindow(10)
        
        # Add events with different status codes
        status_codes = [200, 200, 404, 500, 200, 301, 404, 200, 503, 200]
        for i, status in enumerate(status_codes):
            event = LogEvent(
                timestamp=time.time(),
                raw_line=f"line{i}",
                status_code=status,
                is_error=(status >= 400),
                path=f"/api/endpoint{i}"
            )
            window.add_event(event)
            
        stats = WindowStats(window)
        
        assert stats.total_requests == 10
        assert stats.error_count == 4  # 404, 500, 404, 503
        assert stats.success_count == 6
        assert stats.error_rate == 0.4
        
        # Check status distribution
        dist = stats.status_code_distribution()
        assert dist[200] == 5
        assert dist[404] == 2
        assert dist[500] == 1
        assert dist[503] == 1
        assert dist[301] == 1
        
    def test_top_error_paths(self):
        window = CountWindow(10)
        
        # Add errors with different paths
        paths = ["/api/users", "/api/posts", "/api/users", "/api/users", "/api/posts"]
        for i, path in enumerate(paths):
            event = LogEvent(
                timestamp=time.time(),
                raw_line=f"line{i}",
                status_code=500,
                is_error=True,
                path=path
            )
            window.add_event(event)
            
        stats = WindowStats(window)
        top_paths = stats.top_error_paths(2)
        
        assert len(top_paths) == 2
        assert top_paths[0] == ("/api/users", 3)
        assert top_paths[1] == ("/api/posts", 2)