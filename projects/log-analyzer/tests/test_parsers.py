import pytest
from datetime import datetime

from log_analyzer.parsers import (
    NginxParser, ApacheParser, JsonParser, SyslogParser,
    parse_log_line, detect_format, LogFormat
)


class TestNginxParser:
    def test_parse_standard_log(self):
        parser = NginxParser()
        line = '192.168.1.1 - frank [10/Oct/2023:13:55:36 +0000] "GET /api/users HTTP/1.1" 200 2571'
        
        result = parser.parse(line)
        
        assert result is not None
        assert result["ip"] == "192.168.1.1"
        assert result["user"] == "frank"
        assert result["method"] == "GET"
        assert result["path"] == "/api/users"
        assert result["protocol"] == "HTTP/1.1"
        assert result["status_code"] == 200
        assert result["bytes"] == 2571
        assert result["format"] == "nginx"
        
    def test_parse_no_user(self):
        parser = NginxParser()
        line = '10.0.0.1 - - [10/Oct/2023:13:55:36 +0000] "POST /api/login HTTP/2" 401 125'
        
        result = parser.parse(line)
        
        assert result is not None
        assert result["ip"] == "10.0.0.1"
        assert result["user"] is None
        assert result["method"] == "POST"
        assert result["status_code"] == 401
        
    def test_parse_invalid(self):
        parser = NginxParser()
        line = 'This is not a valid nginx log'
        
        result = parser.parse(line)
        assert result is None


class TestApacheParser:
    def test_parse_combined_log(self):
        parser = ApacheParser()
        line = '192.168.1.1 - frank [10/Oct/2023:13:55:36 +0000] "GET /index.html HTTP/1.1" 200 2571 "http://example.com/" "Mozilla/5.0"'
        
        result = parser.parse(line)
        
        assert result is not None
        assert result["ip"] == "192.168.1.1"
        assert result["user"] == "frank"
        assert result["method"] == "GET"
        assert result["path"] == "/index.html"
        assert result["status_code"] == 200
        assert result["bytes"] == 2571
        assert result["referrer"] == "http://example.com/"
        assert result["user_agent"] == "Mozilla/5.0"
        assert result["format"] == "apache"
        
    def test_parse_no_referrer(self):
        parser = ApacheParser()
        line = '10.0.0.1 - - [10/Oct/2023:13:55:36 +0000] "GET /api/data HTTP/1.1" 500 0 "-" "curl/7.68.0"'
        
        result = parser.parse(line)
        
        assert result is not None
        assert result["status_code"] == 500
        assert result["referrer"] is None
        assert result["bytes"] == 0


class TestJsonParser:
    def test_parse_standard_json(self):
        parser = JsonParser()
        line = '{"timestamp": 1696944936, "status": 200, "method": "GET", "path": "/api/users", "ip": "192.168.1.1"}'
        
        result = parser.parse(line)
        
        assert result is not None
        assert result["timestamp"] == 1696944936.0
        assert result["status_code"] == 200
        assert result["method"] == "GET"
        assert result["path"] == "/api/users"
        assert result["ip"] == "192.168.1.1"
        assert result["format"] == "json"
        
    def test_parse_iso_timestamp(self):
        parser = JsonParser()
        line = '{"timestamp": "2023-10-10T13:55:36Z", "status_code": "404", "url": "/missing"}'
        
        result = parser.parse(line)
        
        assert result is not None
        assert isinstance(result["timestamp"], float)
        assert result["status_code"] == 404  # Should convert string to int
        assert result["path"] == "/missing"
        
    def test_parse_nested_fields(self):
        parser = JsonParser()
        line = '{"@timestamp": "2023-10-10T13:55:36+00:00", "level": "ERROR", "message": "Database connection failed"}'
        
        result = parser.parse(line)
        
        assert result is not None
        assert result["level"] == "ERROR"
        assert result["message"] == "Database connection failed"
        
    def test_parse_invalid_json(self):
        parser = JsonParser()
        line = 'This is not JSON'
        
        result = parser.parse(line)
        assert result is None


class TestSyslogParser:
    def test_parse_standard_syslog(self):
        parser = SyslogParser()
        line = 'Oct 10 13:55:36 webserver nginx[1234]: 192.168.1.1 - - [10/Oct/2023:13:55:36 +0000] "GET /" 200'
        
        result = parser.parse(line)
        
        assert result is not None
        assert result["hostname"] == "webserver"
        assert result["program"] == "nginx"
        assert result["pid"] == 1234
        assert "192.168.1.1" in result["message"]
        assert result["format"] == "syslog"
        
    def test_parse_no_pid(self):
        parser = SyslogParser()
        line = 'Oct 10 13:55:36 dbserver postgres: ERROR: connection refused'
        
        result = parser.parse(line)
        
        assert result is not None
        assert result["program"] == "postgres"
        assert result["pid"] is None
        assert result["is_error"] is True  # Should detect error keyword
        assert "connection refused" in result["message"]
        
    def test_error_detection(self):
        parser = SyslogParser()
        
        # Should detect various error keywords
        error_lines = [
            'Oct 10 13:55:36 server app: ERROR: Something went wrong',
            'Oct 10 13:55:36 server app: Failed to connect',
            'Oct 10 13:55:36 server app: Critical issue detected',
            'Oct 10 13:55:36 server app: Alert: System down'
        ]
        
        for line in error_lines:
            result = parser.parse(line)
            assert result["is_error"] is True
            
        # Should not detect as error
        ok_line = 'Oct 10 13:55:36 server app: Successfully connected'
        result = parser.parse(ok_line)
        assert result["is_error"] is False


class TestAutoDetection:
    def test_parse_log_line_auto(self):
        # Test auto-detection
        lines = [
            ('192.168.1.1 - - [10/Oct/2023:13:55:36 +0000] "GET / HTTP/1.1" 200 1234', "nginx"),
            ('{"status": 500, "message": "Error"}', "json"),
            ('Oct 10 13:55:36 server app: Test message', "syslog")
        ]
        
        for line, expected_format in lines:
            result = parse_log_line(line)
            assert result is not None
            assert result["format"] == expected_format
            
    def test_parse_log_line_specified_format(self):
        # Test with specified format
        line = '192.168.1.1 - - [10/Oct/2023:13:55:36 +0000] "GET / HTTP/1.1" 200 1234'
        
        result = parse_log_line(line, LogFormat.NGINX)
        assert result is not None
        assert result["format"] == "nginx"
        
        # Should return None if format doesn't match
        result = parse_log_line(line, LogFormat.JSON)
        assert result is None
        
    def test_detect_format(self):
        nginx_lines = [
            '192.168.1.1 - - [10/Oct/2023:13:55:36 +0000] "GET / HTTP/1.1" 200 1234',
            '10.0.0.1 - user [10/Oct/2023:13:55:37 +0000] "POST /api HTTP/1.1" 201 567'
        ] * 10
        
        format = detect_format(nginx_lines)
        assert format == LogFormat.NGINX
        
        json_lines = [
            '{"status": 200, "path": "/"}',
            '{"status": 404, "path": "/missing"}'
        ] * 10
        
        format = detect_format(json_lines)
        assert format == LogFormat.JSON