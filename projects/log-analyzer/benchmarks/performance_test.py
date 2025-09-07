#!/usr/bin/env python3
"""
Performance benchmarks for log analyzer
"""

import time
import random
import string
import statistics
from datetime import datetime
import multiprocessing as mp

from log_analyzer import LogAnalyzer, StreamingAnalyzer, TimeWindow, AnalyzerConfig


def generate_log_batch(size=1000):
    """Generate a batch of log lines"""
    lines = []
    for _ in range(size):
        ip = f"{random.randint(1,255)}.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,255)}"
        timestamp = datetime.now().strftime("%d/%b/%Y:%H:%M:%S +0000")
        path = f"/api/{random.choice(['users', 'posts', 'auth'])}/{random.randint(1,1000)}"
        status = random.choice([200]*8 + [404, 500])  # 20% error rate
        size = random.randint(100, 5000)
        
        line = f'{ip} - - [{timestamp}] "GET {path} HTTP/1.1" {status} {size}'
        lines.append(line)
        
    return lines


def benchmark_throughput(analyzer_class, num_lines=1_000_000, batch_size=10_000):
    """Benchmark throughput for an analyzer"""
    
    config = AnalyzerConfig(
        window=TimeWindow(60),
        error_threshold=0.10
    )
    
    if analyzer_class == StreamingAnalyzer:
        analyzer = analyzer_class(config, num_workers=4)
    else:
        analyzer = analyzer_class(config)
        
    analyzer.start()
    
    print(f"\nBenchmarking {analyzer_class.__name__}")
    print(f"Processing {num_lines:,} log lines in batches of {batch_size:,}")
    
    start_time = time.time()
    
    for i in range(0, num_lines, batch_size):
        batch = generate_log_batch(batch_size)
        for line in batch:
            analyzer.process_line(line)
            
        # Print progress
        if (i + batch_size) % 100_000 == 0:
            elapsed = time.time() - start_time
            rate = (i + batch_size) / elapsed
            print(f"  Processed: {i + batch_size:,} | Rate: {rate:,.0f} lines/sec")
    
    # Wait for queue to drain
    time.sleep(1)
    analyzer.stop()
    
    total_time = time.time() - start_time
    throughput = num_lines / total_time
    
    metrics = analyzer.get_metrics()
    
    print(f"\nResults for {analyzer_class.__name__}:")
    print(f"  Total time: {total_time:.2f} seconds")
    print(f"  Throughput: {throughput:,.0f} lines/second")
    print(f"  Processed: {metrics['processed_count']:,}")
    print(f"  Dropped: {metrics['dropped_count']:,}")
    
    return throughput


def benchmark_latency(num_requests=10_000):
    """Benchmark processing latency"""
    
    config = AnalyzerConfig(
        window=TimeWindow(60),
        error_threshold=0.10
    )
    
    analyzer = LogAnalyzer(config)
    analyzer.start()
    
    print(f"\nBenchmarking latency with {num_requests:,} requests")
    
    latencies = []
    
    for i in range(num_requests):
        line = generate_log_batch(1)[0]
        
        start = time.perf_counter()
        analyzer.process_line(line)
        end = time.perf_counter()
        
        latencies.append((end - start) * 1000)  # Convert to milliseconds
        
        if (i + 1) % 1000 == 0:
            print(f"  Processed: {i + 1:,}")
    
    analyzer.stop()
    
    # Calculate statistics
    latencies.sort()
    p50 = latencies[int(len(latencies) * 0.50)]
    p95 = latencies[int(len(latencies) * 0.95)]
    p99 = latencies[int(len(latencies) * 0.99)]
    
    print(f"\nLatency Results:")
    print(f"  Mean: {statistics.mean(latencies):.3f} ms")
    print(f"  P50:  {p50:.3f} ms")
    print(f"  P95:  {p95:.3f} ms")
    print(f"  P99:  {p99:.3f} ms")
    print(f"  Max:  {max(latencies):.3f} ms")


def benchmark_memory():
    """Benchmark memory usage with different window sizes"""
    
    import psutil
    import os
    
    pid = os.getpid()
    process = psutil.Process(pid)
    
    print("\nBenchmarking memory usage")
    
    window_sizes = [10, 60, 300, 600]  # seconds
    
    for window_size in window_sizes:
        config = AnalyzerConfig(
            window=TimeWindow(window_size),
            error_threshold=0.10
        )
        
        analyzer = LogAnalyzer(config)
        analyzer.start()
        
        # Get baseline memory
        baseline_mem = process.memory_info().rss / 1024 / 1024  # MB
        
        # Process logs for window duration
        print(f"\n  Window size: {window_size}s")
        
        lines_to_process = window_size * 1000  # Approximate lines per second
        batch = generate_log_batch(lines_to_process)
        
        for line in batch:
            analyzer.process_line(line)
        
        # Let it stabilize
        time.sleep(2)
        
        # Measure memory
        current_mem = process.memory_info().rss / 1024 / 1024  # MB
        mem_increase = current_mem - baseline_mem
        
        stats = analyzer.get_stats()
        
        print(f"    Window events: {stats.total_requests}")
        print(f"    Memory usage: {current_mem:.1f} MB (Δ {mem_increase:.1f} MB)")
        print(f"    Memory per event: {mem_increase / stats.total_requests * 1000:.2f} KB")
        
        analyzer.stop()
        del analyzer


def benchmark_concurrent_load():
    """Benchmark under concurrent load"""
    
    def worker(worker_id, num_lines, results_queue):
        """Worker process that generates and processes logs"""
        config = AnalyzerConfig(
            window=TimeWindow(60),
            error_threshold=0.10
        )
        
        analyzer = StreamingAnalyzer(config, num_workers=2)
        analyzer.start()
        
        start = time.time()
        
        for i in range(num_lines):
            line = f'192.168.1.{worker_id} - - [10/Oct/2023:13:55:36 +0000] "GET /api/{i} HTTP/1.1" {200 if i % 10 else 500} 1234'
            analyzer.process_line(line)
        
        # Wait for processing
        time.sleep(1)
        analyzer.stop()
        
        duration = time.time() - start
        throughput = num_lines / duration
        
        results_queue.put({
            'worker_id': worker_id,
            'throughput': throughput,
            'processed': analyzer.get_metrics()['processed_count']
        })
    
    print("\nBenchmarking concurrent load")
    
    num_workers = mp.cpu_count()
    lines_per_worker = 100_000
    
    print(f"  Workers: {num_workers}")
    print(f"  Lines per worker: {lines_per_worker:,}")
    
    results_queue = mp.Queue()
    processes = []
    
    start_time = time.time()
    
    for i in range(num_workers):
        p = mp.Process(target=worker, args=(i, lines_per_worker, results_queue))
        p.start()
        processes.append(p)
    
    # Wait for all to complete
    for p in processes:
        p.join()
    
    total_time = time.time() - start_time
    
    # Collect results
    total_throughput = 0
    total_processed = 0
    
    while not results_queue.empty():
        result = results_queue.get()
        total_throughput += result['throughput']
        total_processed += result['processed']
        print(f"  Worker {result['worker_id']}: {result['throughput']:,.0f} lines/sec")
    
    print(f"\nConcurrent results:")
    print(f"  Total time: {total_time:.2f} seconds")
    print(f"  Combined throughput: {total_throughput:,.0f} lines/second")
    print(f"  Total processed: {total_processed:,}")


if __name__ == "__main__":
    print("Log Analyzer Performance Benchmarks")
    print("=" * 50)
    
    # Throughput benchmarks
    single_throughput = benchmark_throughput(LogAnalyzer)
    streaming_throughput = benchmark_throughput(StreamingAnalyzer)
    
    print(f"\nThroughput improvement: {streaming_throughput/single_throughput:.2f}x")
    
    # Latency benchmark
    benchmark_latency()
    
    # Memory benchmark
    benchmark_memory()
    
    # Concurrent load
    benchmark_concurrent_load()
    
    print("\n" + "=" * 50)
    print("Benchmarks complete!")