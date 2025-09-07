from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional, Callable, Dict, Any, List
import json
import requests
from enum import Enum
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


class AlertChannel(Enum):
    WEBHOOK = "webhook"
    EMAIL = "email"
    SLACK = "slack"
    PAGERDUTY = "pagerduty"
    CUSTOM = "custom"


@dataclass
class Alert:
    """Alert data structure"""
    message: str
    error_rate: float
    threshold: float
    window_stats: Dict[str, Any]
    timestamp: datetime
    severity: str = "warning"
    
    def to_dict(self) -> dict:
        return {
            "message": self.message,
            "error_rate": self.error_rate,
            "threshold": self.threshold,
            "window_stats": self.window_stats,
            "timestamp": self.timestamp.isoformat(),
            "severity": self.severity
        }
        
    def to_json(self) -> str:
        return json.dumps(self.to_dict())


class AlertHandler:
    """Base class for alert handlers"""
    
    def send(self, alert: Alert) -> bool:
        raise NotImplementedError


class WebhookHandler(AlertHandler):
    """Send alerts via HTTP webhook"""
    
    def __init__(self, url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 30):
        self.url = url
        self.headers = headers or {"Content-Type": "application/json"}
        self.timeout = timeout
        
    def send(self, alert: Alert) -> bool:
        try:
            response = requests.post(
                self.url,
                json=alert.to_dict(),
                headers=self.headers,
                timeout=self.timeout
            )
            return response.status_code < 400
        except Exception as e:
            print(f"Failed to send webhook: {e}")
            return False


class EmailHandler(AlertHandler):
    """Send alerts via email"""
    
    def __init__(self, smtp_host: str, smtp_port: int, username: str, password: str,
                 from_email: str, to_emails: List[str]):
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.username = username
        self.password = password
        self.from_email = from_email
        self.to_emails = to_emails
        
    def send(self, alert: Alert) -> bool:
        try:
            msg = MIMEMultipart()
            msg["From"] = self.from_email
            msg["To"] = ", ".join(self.to_emails)
            msg["Subject"] = f"Log Analyzer Alert: {alert.severity.upper()}"
            
            body = f"""
Log Analyzer Alert

{alert.message}

Details:
- Error Rate: {alert.error_rate:.2%}
- Threshold: {alert.threshold:.2%}
- Time: {alert.timestamp}
- Total Requests: {alert.window_stats.get('total_requests', 'N/A')}
- Error Count: {alert.window_stats.get('error_count', 'N/A')}

Top Error Paths:
{self._format_paths(alert.window_stats.get('top_error_paths', []))}

Status Code Distribution:
{self._format_status_codes(alert.window_stats.get('status_distribution', {}))}
"""
            
            msg.attach(MIMEText(body, "plain"))
            
            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                server.starttls()
                server.login(self.username, self.password)
                server.send_message(msg)
                
            return True
            
        except Exception as e:
            print(f"Failed to send email: {e}")
            return False
            
    def _format_paths(self, paths: List[tuple]) -> str:
        if not paths:
            return "  None"
        return "\n".join(f"  {path}: {count} errors" for path, count in paths[:5])
        
    def _format_status_codes(self, codes: dict) -> str:
        if not codes:
            return "  None"
        return "\n".join(f"  {code}: {count} requests" for code, count in sorted(codes.items()))


class SlackHandler(AlertHandler):
    """Send alerts to Slack"""
    
    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url
        
    def send(self, alert: Alert) -> bool:
        try:
            color = {
                "info": "#36a64f",
                "warning": "#ff9800",
                "error": "#f44336",
                "critical": "#9c27b0"
            }.get(alert.severity, "#808080")
            
            payload = {
                "attachments": [{
                    "color": color,
                    "title": "Log Analyzer Alert",
                    "text": alert.message,
                    "fields": [
                        {"title": "Error Rate", "value": f"{alert.error_rate:.2%}", "short": True},
                        {"title": "Threshold", "value": f"{alert.threshold:.2%}", "short": True},
                        {"title": "Total Requests", "value": str(alert.window_stats.get('total_requests', 0)), "short": True},
                        {"title": "Error Count", "value": str(alert.window_stats.get('error_count', 0)), "short": True}
                    ],
                    "timestamp": int(alert.timestamp.timestamp()),
                    "footer": "Log Analyzer"
                }]
            }
            
            response = requests.post(self.webhook_url, json=payload, timeout=30)
            return response.status_code == 200
            
        except Exception as e:
            print(f"Failed to send Slack alert: {e}")
            return False


class AlertManager:
    """Manages alerts with cooldown and multiple channels"""
    
    def __init__(self, cooldown_seconds: int = 300, on_alert: Optional[Callable[[Alert], None]] = None):
        self.cooldown_seconds = cooldown_seconds
        self.on_alert = on_alert
        self.handlers: Dict[AlertChannel, AlertHandler] = {}
        self.last_alert_time: Optional[datetime] = None
        self.alert_history: List[Alert] = []
        
    def add_handler(self, channel: AlertChannel, handler: AlertHandler):
        """Add an alert handler"""
        self.handlers[channel] = handler
        
    def trigger(self, alert: Alert) -> bool:
        """Trigger an alert if cooldown period has passed"""
        
        # Check cooldown
        if self.last_alert_time:
            time_since_last = datetime.now() - self.last_alert_time
            if time_since_last < timedelta(seconds=self.cooldown_seconds):
                return False
                
        # Update last alert time
        self.last_alert_time = datetime.now()
        self.alert_history.append(alert)
        
        # Trim history (keep last 100)
        if len(self.alert_history) > 100:
            self.alert_history = self.alert_history[-100:]
            
        # Send through all handlers
        success = False
        for channel, handler in self.handlers.items():
            try:
                if handler.send(alert):
                    success = True
            except Exception as e:
                print(f"Failed to send alert via {channel}: {e}")
                
        # Call custom callback if provided
        if self.on_alert:
            try:
                self.on_alert(alert)
                success = True
            except Exception as e:
                print(f"Failed to call alert callback: {e}")
                
        return success
        
    def get_history(self, limit: int = 10) -> List[Alert]:
        """Get recent alert history"""
        return self.alert_history[-limit:]
        
    def reset_cooldown(self):
        """Reset the cooldown timer"""
        self.last_alert_time = None