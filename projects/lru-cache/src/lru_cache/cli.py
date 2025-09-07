#!/usr/bin/env python3
"""
CLI interface for LRU cache
"""

import click
import json
import requests
import time
from typing import Dict, Any


class CacheClient:
    """Client for interacting with LRU cache server"""
    
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip('/')
        
    def get(self, key: str) -> Any:
        """Get value from cache"""
        response = requests.get(f"{self.base_url}/cache/{key}")
        if response.status_code == 200:
            return response.json()["value"]
        elif response.status_code == 404:
            return None
        else:
            response.raise_for_status()
            
    def put(self, key: str, value: Any, ttl: int = None) -> bool:
        """Put value in cache"""
        data = {"value": value}
        if ttl:
            data["ttl"] = ttl
            
        response = requests.put(f"{self.base_url}/cache/{key}", json=data)
        return response.status_code == 200
        
    def delete(self, key: str) -> bool:
        """Delete key from cache"""
        response = requests.delete(f"{self.base_url}/cache/{key}")
        return response.status_code == 200
        
    def clear(self) -> bool:
        """Clear all cache entries"""
        response = requests.delete(f"{self.base_url}/cache")
        return response.status_code == 200
        
    def stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        response = requests.get(f"{self.base_url}/stats")
        if response.status_code == 200:
            return response.json()
        else:
            response.raise_for_status()
            
    def health(self) -> Dict[str, Any]:
        """Check server health"""
        response = requests.get(f"{self.base_url}/")
        if response.status_code == 200:
            return response.json()
        else:
            response.raise_for_status()


@click.group()
@click.option('--server', default='http://localhost:8080', help='Cache server URL')
@click.pass_context
def cli(ctx, server):
    """LRU Cache CLI client"""
    ctx.ensure_object(dict)
    ctx.obj['client'] = CacheClient(server)


@cli.command()
@click.argument('key')
@click.pass_context
def get(ctx, key):
    """Get value from cache"""
    client = ctx.obj['client']
    try:
        value = client.get(key)
        if value is not None:
            if isinstance(value, (dict, list)):
                click.echo(json.dumps(value, indent=2))
            else:
                click.echo(value)
        else:
            click.echo(f"Key '{key}' not found", err=True)
    except requests.RequestException as e:
        click.echo(f"Error: {e}", err=True)


@cli.command()
@click.argument('key')
@click.argument('value')
@click.option('--ttl', type=int, help='TTL in seconds')
@click.pass_context
def put(ctx, key, value, ttl):
    """Put value in cache"""
    client = ctx.obj['client']
    
    # Try to parse as JSON, otherwise treat as string
    try:
        parsed_value = json.loads(value)
    except json.JSONDecodeError:
        parsed_value = value
        
    try:
        success = client.put(key, parsed_value, ttl)
        if success:
            click.echo(f"Set {key} = {value}")
            if ttl:
                click.echo(f"TTL: {ttl} seconds")
        else:
            click.echo("Failed to set value", err=True)
    except requests.RequestException as e:
        click.echo(f"Error: {e}", err=True)


@cli.command()
@click.argument('key')
@click.pass_context
def delete(ctx, key):
    """Delete key from cache"""
    client = ctx.obj['client']
    try:
        success = client.delete(key)
        if success:
            click.echo(f"Deleted {key}")
        else:
            click.echo(f"Key '{key}' not found", err=True)
    except requests.RequestException as e:
        click.echo(f"Error: {e}", err=True)


@cli.command()
@click.pass_context
def clear(ctx):
    """Clear all cache entries"""
    client = ctx.obj['client']
    if click.confirm('Are you sure you want to clear the entire cache?'):
        try:
            success = client.clear()
            if success:
                click.echo("Cache cleared")
            else:
                click.echo("Failed to clear cache", err=True)
        except requests.RequestException as e:
            click.echo(f"Error: {e}", err=True)


@cli.command()
@click.option('--watch', '-w', is_flag=True, help='Watch stats continuously')
@click.option('--interval', default=2, help='Refresh interval for watch mode')
@click.pass_context
def stats(ctx, watch, interval):
    """Show cache statistics"""
    client = ctx.obj['client']
    
    def show_stats():
        try:
            stats = client.stats()
            
            click.clear()
            click.echo("LRU Cache Statistics")
            click.echo("=" * 50)
            click.echo(f"Size: {stats['size']:,} / {stats['capacity']:,}")
            click.echo(f"Memory: {stats['memory_mb']:.1f} MB")
            click.echo(f"Hit rate: {stats['hit_rate']:.2%}")
            click.echo(f"Requests/sec: {stats['requests_per_second']:,.0f}")
            click.echo()
            
            click.echo("Operations:")
            click.echo(f"  Hits: {stats['hits']:,}")
            click.echo(f"  Misses: {stats['misses']:,}")
            click.echo(f"  Puts: {stats['puts']:,}")
            click.echo(f"  Deletes: {stats['deletes']:,}")
            click.echo(f"  Evictions: {stats['evictions']:,}")
            click.echo()
            
            click.echo("Latency (ms):")
            click.echo(f"  GET - P50: {stats['latency_ms']['get']['p50']:.2f}")
            click.echo(f"      - P95: {stats['latency_ms']['get']['p95']:.2f}")
            click.echo(f"      - P99: {stats['latency_ms']['get']['p99']:.2f}")
            click.echo(f"  PUT - P50: {stats['latency_ms']['put']['p50']:.2f}")
            click.echo(f"      - P95: {stats['latency_ms']['put']['p95']:.2f}")
            click.echo(f"      - P99: {stats['latency_ms']['put']['p99']:.2f}")
            
            if watch:
                click.echo(f"\nRefreshing every {interval}s... (Ctrl+C to exit)")
            
        except requests.RequestException as e:
            click.echo(f"Error: {e}", err=True)
    
    if watch:
        try:
            while True:
                show_stats()
                time.sleep(interval)
        except KeyboardInterrupt:
            click.echo("\nStopped watching")
    else:
        show_stats()


@cli.command()
@click.pass_context
def health(ctx):
    """Check server health"""
    client = ctx.obj['client']
    try:
        health_info = client.health()
        click.echo(f"Service: {health_info['service']}")
        click.echo(f"Status: {health_info['status']}")
        click.echo(f"Timestamp: {health_info['timestamp']}")
    except requests.RequestException as e:
        click.echo(f"Error: {e}", err=True)


@cli.command()
@click.argument('filename', type=click.File('r'))
@click.option('--ttl', type=int, help='TTL in seconds for all items')
@click.pass_context
def load(ctx, filename, ttl):
    """Load data from JSON file into cache"""
    client = ctx.obj['client']
    
    try:
        data = json.load(filename)
        
        if not isinstance(data, dict):
            click.echo("JSON file must contain a dictionary", err=True)
            return
            
        count = 0
        errors = 0
        
        with click.progressbar(data.items()) as items:
            for key, value in items:
                try:
                    client.put(str(key), value, ttl)
                    count += 1
                except requests.RequestException:
                    errors += 1
                    
        click.echo(f"Loaded {count} items")
        if errors:
            click.echo(f"Failed to load {errors} items", err=True)
            
    except json.JSONDecodeError as e:
        click.echo(f"Invalid JSON: {e}", err=True)
    except requests.RequestException as e:
        click.echo(f"Error: {e}", err=True)


@cli.command()
@click.argument('filename', type=click.File('w'))
@click.pass_context
def dump(ctx, filename):
    """Dump cache contents to JSON file"""
    click.echo("Note: This requires server-side snapshot support", err=True)
    click.echo("Use POST /snapshot endpoint instead", err=True)


@cli.command()
@click.argument('key_pattern')
@click.option('--count', default=1000, help='Number of operations')
@click.option('--concurrency', default=1, help='Number of concurrent clients')
@click.pass_context
def benchmark(ctx, key_pattern, count, concurrency):
    """Benchmark cache performance"""
    client = ctx.obj['client']
    
    import concurrent.futures
    import random
    import time
    
    def worker(worker_id):
        ops = count // concurrency
        start_time = time.perf_counter()
        
        for i in range(ops):
            key = key_pattern.format(worker=worker_id, i=i, 
                                   rand=random.randint(0, ops))
            
            if random.random() < 0.8:  # 80% reads
                client.get(key)
            else:  # 20% writes
                client.put(key, {"value": i, "worker": worker_id})
                
        return time.perf_counter() - start_time
    
    click.echo(f"Benchmarking with {count} operations, {concurrency} workers...")
    
    start_time = time.perf_counter()
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [executor.submit(worker, i) for i in range(concurrency)]
        times = [f.result() for f in concurrent.futures.as_completed(futures)]
    
    total_time = time.perf_counter() - start_time
    avg_time = sum(times) / len(times)
    
    click.echo(f"Total time: {total_time:.2f}s")
    click.echo(f"Avg worker time: {avg_time:.2f}s")
    click.echo(f"Throughput: {count / total_time:,.0f} ops/sec")
    
    # Show final stats
    click.echo("\nFinal cache stats:")
    ctx.invoke(stats)


def main():
    """Main CLI entry point"""
    cli()


if __name__ == "__main__":
    main()