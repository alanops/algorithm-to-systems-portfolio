import re
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any
import json


class LogFormat(Enum):
    NGINX = "nginx"
    APACHE = "apache"
    JSON = "json"
    SYSLOG = "syslog"
    CUSTOM = "custom"


class LogParser:
    """Base parser for log lines"""
    
    def parse(self, line: str) -> Optional[Dict[str, Any]]:
        raise NotImplementedError


class NginxParser(LogParser):
    """Parse nginx access logs"""
    
    # Default nginx log format
    # $remote_addr - $remote_user [$time_local] "$request" $status $body_bytes_sent
    PATTERN = re.compile(
        r'(?P<ip>\d+\.\d+\.\d+\.\d+) - (?P<user>[^ ]+) \[(?P<time>[^\]]+)\] '
        r'"(?P<method>\w+) (?P<path>[^ ]+) (?P<protocol>[^"]+)" '
        r'(?P<status>\d+) (?P<bytes>\d+)'
    )
    
    def parse(self, line: str) -> Optional[Dict[str, Any]]:
        match = self.PATTERN.match(line)
        if not match:
            return None
            
        data = match.groupdict()
        
        # Parse timestamp
        timestamp = self._parse_timestamp(data["time"])
        
        return {
            "timestamp": timestamp,
            "ip": data["ip"],
            "user": data["user"] if data["user"] != "-" else None,
            "method": data["method"],
            "path": data["path"],
            "protocol": data["protocol"],
            "status_code": int(data["status"]),
            "bytes": int(data["bytes"]),
            "format": "nginx"
        }
        
    def _parse_timestamp(self, time_str: str) -> float:
        # nginx default format: 10/Oct/2023:13:55:36 +0000
        try:
            dt = datetime.strptime(time_str, "%d/%b/%Y:%H:%M:%S %z")
            return dt.timestamp()
        except:
            # Fallback to current time if parsing fails
            return datetime.now().timestamp()


class ApacheParser(LogParser):
    """Parse Apache access logs"""
    
    # Apache combined log format
    PATTERN = re.compile(
        r'(?P<ip>\d+\.\d+\.\d+\.\d+) - (?P<user>[^ ]+) \[(?P<time>[^\]]+)\] '
        r'"(?P<method>\w+) (?P<path>[^ ]+) (?P<protocol>[^"]+)" '
        r'(?P<status>\d+) (?P<bytes>\d+) "(?P<referrer>[^"]*)" "(?P<agent>[^"]*)"'
    )
    
    def parse(self, line: str) -> Optional[Dict[str, Any]]:
        match = self.PATTERN.match(line)
        if not match:
            return None
            
        data = match.groupdict()
        timestamp = self._parse_timestamp(data["time"])
        
        return {
            "timestamp": timestamp,
            "ip": data["ip"],
            "user": data["user"] if data["user"] != "-" else None,
            "method": data["method"],
            "path": data["path"],
            "protocol": data["protocol"],
            "status_code": int(data["status"]),
            "bytes": int(data["bytes"]) if data["bytes"] != "-" else 0,
            "referrer": data["referrer"] if data["referrer"] != "-" else None,
            "user_agent": data["agent"],
            "format": "apache"
        }
        
    def _parse_timestamp(self, time_str: str) -> float:
        # Apache format: 10/Oct/2023:13:55:36 +0000
        try:
            dt = datetime.strptime(time_str, "%d/%b/%Y:%H:%M:%S %z")
            return dt.timestamp()
        except:
            return datetime.now().timestamp()


class JsonParser(LogParser):
    """Parse JSON formatted logs"""
    
    def parse(self, line: str) -> Optional[Dict[str, Any]]:
        try:
            data = json.loads(line)
            
            # Try to extract common fields
            result = {
                "timestamp": self._extract_timestamp(data),
                "format": "json"
            }
            
            # Common field mappings
            field_mappings = {
                "status": "status_code",
                "status_code": "status_code",
                "method": "method",
                "path": "path",
                "url": "path",
                "ip": "ip",
                "remote_addr": "ip",
                "user": "user",
                "error": "error",
                "message": "message",
                "level": "level"
            }
            
            for json_field, result_field in field_mappings.items():
                if json_field in data:
                    result[result_field] = data[json_field]
                    
            # Convert status to int if present
            if "status_code" in result and isinstance(result["status_code"], str):
                try:
                    result["status_code"] = int(result["status_code"])
                except:
                    pass
                    
            return result
            
        except json.JSONDecodeError:
            return None
            
    def _extract_timestamp(self, data: dict) -> float:
        # Try common timestamp fields
        for field in ["timestamp", "@timestamp", "time", "datetime", "ts"]:
            if field in data:
                value = data[field]
                if isinstance(value, (int, float)):
                    return float(value)
                elif isinstance(value, str):
                    try:
                        # Try ISO format first
                        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
                        return dt.timestamp()
                    except:
                        pass
                        
        return datetime.now().timestamp()


class SyslogParser(LogParser):
    """Parse syslog format"""
    
    PATTERN = re.compile(
        r'(?P<timestamp>\w+ \d+ \d+:\d+:\d+) (?P<hostname>[^ ]+) '
        r'(?P<program>[^\[\]:]+)(?:\[(?P<pid>\d+)\])?: (?P<message>.*)'
    )
    
    def parse(self, line: str) -> Optional[Dict[str, Any]]:
        match = self.PATTERN.match(line)
        if not match:
            return None
            
        data = match.groupdict()
        
        # Parse syslog timestamp (assumes current year)
        timestamp = self._parse_timestamp(data["timestamp"])
        
        # Try to detect errors from message
        message = data["message"].lower()
        is_error = any(keyword in message for keyword in ["error", "fail", "critical", "alert"])
        
        return {
            "timestamp": timestamp,
            "hostname": data["hostname"],
            "program": data["program"],
            "pid": int(data["pid"]) if data["pid"] else None,
            "message": data["message"],
            "is_error": is_error,
            "format": "syslog"
        }
        
    def _parse_timestamp(self, time_str: str) -> float:
        # Syslog format: Oct 10 13:55:36
        current_year = datetime.now().year
        try:
            dt = datetime.strptime(f"{current_year} {time_str}", "%Y %b %d %H:%M:%S")
            return dt.timestamp()
        except:
            return datetime.now().timestamp()


# Parser factory
PARSERS = {
    LogFormat.NGINX: NginxParser(),
    LogFormat.APACHE: ApacheParser(),
    LogFormat.JSON: JsonParser(),
    LogFormat.SYSLOG: SyslogParser()
}


def parse_log_line(line: str, format: LogFormat = None) -> Optional[Dict[str, Any]]:
    """Parse a log line using the appropriate parser"""
    
    line = line.strip()
    if not line:
        return None
        
    if format:
        # Use specified format
        parser = PARSERS.get(format)
        if parser:
            return parser.parse(line)
    else:
        # Auto-detect format
        # Try JSON first (most distinctive)
        if line.startswith("{"):
            result = PARSERS[LogFormat.JSON].parse(line)
            if result:
                return result
                
        # Try other parsers
        for format_type, parser in PARSERS.items():
            if format_type != LogFormat.JSON:
                result = parser.parse(line)
                if result:
                    return result
                    
    return None


def detect_format(lines: list) -> Optional[LogFormat]:
    """Auto-detect log format from sample lines"""
    format_counts = {}
    
    for line in lines[:100]:  # Check first 100 lines
        parsed = parse_log_line(line)
        if parsed and "format" in parsed:
            format_name = parsed["format"]
            format_counts[format_name] = format_counts.get(format_name, 0) + 1
            
    if format_counts:
        # Return most common format
        best_format = max(format_counts, key=format_counts.get)
        return LogFormat(best_format)
        
    return None