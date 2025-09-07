#!/usr/bin/env python3
"""
Demo script showing log analyzer capabilities
"""

import time
import random
from datetime import datetime
import threading

from log_analyzer import LogAnalyzer, TimeWindow, AnalyzerConfig


def generate_log_line(error_rate=0.05):
    """Generate a realistic nginx log line"""
    
    # Random IP
    ip = f"{random.randint(1,255)}.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,255)}"
    
    # Random timestamp (current time)
    timestamp = datetime.now().strftime("%d/%b/%Y:%H:%M:%S +0000")
    
    # Random endpoint
    endpoints = [
        "/api/users", "/api/posts", "/api/comments", 
        "/api/auth/login", "/api/auth/logout",
        "/static/css/main.css", "/static/js/app.js",
        "/", "/about", "/contact"
    ]
    endpoint = random.choice(endpoints)
    
    # Random status (based on error rate)
    if random.random() < error_rate:
        status = random.choice([400, 401, 403, 404, 500, 502, 503])
    else:
        status = random.choice([200, 201, 204, 301, 302])
    
    # Random response size
    size = random.randint(100, 10000)
    
    # Build log line
    return f'{ip} - - [{timestamp}] "GET {endpoint} HTTP/1.1" {status} {size}'


def simulate_traffic_spike():
    """Simulate a traffic pattern with error spike"""
    
    print("Starting log analyzer demo...")
    print("Simulating normal traffic (5% error rate) for 10 seconds")
    print("Then simulating error spike (20% error rate) for 10 seconds")
    print("Then returning to normal...\n")
    
    # Create analyzer with 5-second window and 10% threshold
    config = AnalyzerConfig(
        window=TimeWindow(5),
        error_threshold=0.10,
        on_alert=lambda alert: print(f"\n🚨 ALERT: {alert.message}\n")
    )
    
    analyzer = LogAnalyzer(config)
    analyzer.start()
    
    # Stats printer thread
    def print_stats():
        while True:
            stats = analyzer.get_stats()
            print(f"\r📊 Window stats - Requests: {stats.total_requests:4d} | "
                  f"Errors: {stats.error_count:3d} | "
                  f"Error rate: {stats.error_rate:6.2%}", end='', flush=True)
            time.sleep(0.5)
    
    stats_thread = threading.Thread(target=print_stats, daemon=True)
    stats_thread.start()
    
    try:
        # Phase 1: Normal traffic (10 seconds)
        print("\n--- Phase 1: Normal Traffic (5% errors) ---")
        for i in range(100):
            line = generate_log_line(error_rate=0.05)
            analyzer.process_line(line)
            time.sleep(0.1)
        
        # Phase 2: Error spike (10 seconds)  
        print("\n\n--- Phase 2: Error Spike (20% errors) ---")
        for i in range(100):
            line = generate_log_line(error_rate=0.20)
            analyzer.process_line(line)
            time.sleep(0.1)
        
        # Phase 3: Recovery (10 seconds)
        print("\n\n--- Phase 3: Recovery (5% errors) ---")
        for i in range(100):
            line = generate_log_line(error_rate=0.05)
            analyzer.process_line(line)
            time.sleep(0.1)
            
    except KeyboardInterrupt:
        print("\n\nDemo interrupted")
    finally:
        analyzer.stop()
        
    # Final stats
    final_stats = analyzer.get_stats()
    print(f"\n\nFinal Statistics:")
    print(f"  Total requests: {final_stats.total_requests}")
    print(f"  Total errors: {final_stats.error_count}")
    print(f"  Final error rate: {final_stats.error_rate:.2%}")
    
    # Show top error paths
    top_errors = final_stats.top_error_paths(5)
    if top_errors:
        print(f"\nTop error paths:")
        for path, count in top_errors:
            print(f"  {path}: {count} errors")


def demonstrate_different_windows():
    """Show difference between time and count windows"""
    
    print("\n=== Demonstrating Window Types ===\n")
    
    # Time window
    print("1. Time Window (last 3 seconds):")
    time_window = TimeWindow(3)
    config = AnalyzerConfig(window=time_window, error_threshold=0.15)
    analyzer = LogAnalyzer(config)
    
    # Add events over 5 seconds
    for i in range(10):
        line = generate_log_line(error_rate=0.1)
        event = analyzer.process_line(line)
        if event:
            print(f"   Added: {event.status_code} | Window size: {analyzer.window.size}")
        time.sleep(0.5)
    
    print(f"   Final window size: {analyzer.window.size} (only last 3 seconds)")
    
    # Count window
    print("\n2. Count Window (last 5 requests):")
    from log_analyzer import CountWindow
    count_window = CountWindow(5)
    config = AnalyzerConfig(window=count_window, error_threshold=0.15)
    analyzer = LogAnalyzer(config)
    
    # Add 10 events
    for i in range(10):
        line = generate_log_line(error_rate=0.1)
        event = analyzer.process_line(line)
        if event:
            print(f"   Added: {event.status_code} | Window size: {analyzer.window.size}")
    
    print(f"   Final window size: {analyzer.window.size} (exactly 5 requests)")


if __name__ == "__main__":
    # Run traffic spike simulation
    simulate_traffic_spike()
    
    # Show window types
    print("\n" + "="*50)
    demonstrate_different_windows()