from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
import uvicorn
import click
import yaml
from datetime import datetime
import json

from .cache import LRUCache, PartitionedLRUCache
from .config import CacheConfig, EvictionPolicy


# Request/Response models
class CacheItem(BaseModel):
    value: Any
    ttl: Optional[int] = Field(None, description="TTL in seconds")


class CacheStats(BaseModel):
    hits: int
    misses: int
    hit_rate: float
    puts: int
    deletes: int
    evictions: int
    eviction_rate: float
    size: int
    capacity: int
    memory_mb: float
    uptime_seconds: float
    requests_per_second: float
    latency_ms: Dict[str, Dict[str, float]]


class BatchGetRequest(BaseModel):
    keys: List[str]


class BatchPutRequest(BaseModel):
    items: Dict[str, Any]
    ttl: Optional[int] = None


# Create FastAPI app
app = FastAPI(title="LRU Cache Service", version="1.0.0")

# Global cache instance
cache: Optional[LRUCache] = None


@app.on_event("startup")
async def startup_event():
    """Initialize cache on startup"""
    global cache
    if not cache:
        # Default config if not already set
        config = CacheConfig(capacity=10000, ttl_seconds=3600)
        cache = LRUCache(config)


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "service": "LRU Cache",
        "status": "healthy",
        "timestamp": datetime.now().isoformat()
    }


@app.get("/cache/{key}")
async def get_cache_item(key: str):
    """Get item from cache"""
    value = cache.get(key)
    if value is None:
        raise HTTPException(status_code=404, detail="Key not found")
    return {"key": key, "value": value}


@app.put("/cache/{key}")
async def put_cache_item(key: str, item: CacheItem):
    """Put item in cache"""
    cache.put(key, item.value, item.ttl)
    return {"status": "created", "key": key}


@app.delete("/cache/{key}")
async def delete_cache_item(key: str):
    """Delete item from cache"""
    deleted = cache.delete(key)
    if not deleted:
        raise HTTPException(status_code=404, detail="Key not found")
    return {"status": "deleted", "key": key}


@app.post("/cache/batch/get")
async def batch_get(request: BatchGetRequest):
    """Batch get operation"""
    results = cache.get_many(request.keys)
    return {"found": results, "missing": [k for k in request.keys if k not in results]}


@app.post("/cache/batch/put")
async def batch_put(request: BatchPutRequest):
    """Batch put operation"""
    for key, value in request.items.items():
        cache.put(key, value, request.ttl)
    return {"status": "created", "count": len(request.items)}


@app.delete("/cache")
async def clear_cache():
    """Clear entire cache"""
    cache.clear()
    return {"status": "cleared"}


@app.get("/stats", response_model=CacheStats)
async def get_stats():
    """Get cache statistics"""
    stats = cache.get_stats()
    return CacheStats(
        hits=stats["hits"],
        misses=stats["misses"],
        hit_rate=stats["hit_rate"],
        puts=stats["puts"],
        deletes=stats["deletes"],
        evictions=stats["evictions"],
        eviction_rate=stats["eviction_rate"],
        size=cache.size(),
        capacity=cache.config.capacity,
        memory_mb=cache.current_memory / 1024 / 1024,
        uptime_seconds=stats["uptime_seconds"],
        requests_per_second=stats["requests_per_second"],
        latency_ms=stats["latency_ms"]
    )


@app.get("/metrics")
async def get_metrics():
    """Prometheus-compatible metrics endpoint"""
    stats = cache.get_stats()
    size = cache.size()
    
    metrics = []
    metrics.append(f'# HELP cache_hits_total Total number of cache hits')
    metrics.append(f'# TYPE cache_hits_total counter')
    metrics.append(f'cache_hits_total {stats["hits"]}')
    
    metrics.append(f'# HELP cache_misses_total Total number of cache misses')
    metrics.append(f'# TYPE cache_misses_total counter')
    metrics.append(f'cache_misses_total {stats["misses"]}')
    
    metrics.append(f'# HELP cache_hit_rate Cache hit rate')
    metrics.append(f'# TYPE cache_hit_rate gauge')
    metrics.append(f'cache_hit_rate {stats["hit_rate"]}')
    
    metrics.append(f'# HELP cache_evictions_total Total number of evictions')
    metrics.append(f'# TYPE cache_evictions_total counter')
    metrics.append(f'cache_evictions_total {stats["evictions"]}')
    
    metrics.append(f'# HELP cache_size Current number of items in cache')
    metrics.append(f'# TYPE cache_size gauge')
    metrics.append(f'cache_size {size}')
    
    metrics.append(f'# HELP cache_capacity Maximum cache capacity')
    metrics.append(f'# TYPE cache_capacity gauge')
    metrics.append(f'cache_capacity {cache.config.capacity}')
    
    metrics.append(f'# HELP cache_memory_bytes Current memory usage in bytes')
    metrics.append(f'# TYPE cache_memory_bytes gauge')
    metrics.append(f'cache_memory_bytes {cache.current_memory}')
    
    # Latency metrics
    for operation in ["get", "put"]:
        for percentile in ["p50", "p95", "p99"]:
            value = stats["latency_ms"][operation][percentile]
            metrics.append(f'# HELP cache_{operation}_latency_{percentile}_ms {percentile} latency for {operation} operations')
            metrics.append(f'# TYPE cache_{operation}_latency_{percentile}_ms gauge')
            metrics.append(f'cache_{operation}_latency_{percentile}_ms {value}')
    
    return Response(content="\n".join(metrics), media_type="text/plain")


@app.post("/snapshot")
async def create_snapshot():
    """Create cache snapshot"""
    snapshot = cache.snapshot()
    return {
        "status": "created",
        "size": len(snapshot),
        "timestamp": datetime.now().isoformat()
    }


@app.post("/restore")
async def restore_snapshot(request: Request):
    """Restore from snapshot"""
    data = await request.json()
    cache.restore(data)
    return {
        "status": "restored",
        "size": len(data),
        "timestamp": datetime.now().isoformat()
    }


@app.post("/warm-up")
async def warm_up_cache(request: Request):
    """Warm up cache with data"""
    data = await request.json()
    cache.warm_up(data)
    return {
        "status": "warmed",
        "size": len(data),
        "timestamp": datetime.now().isoformat()
    }


@click.command()
@click.option('--host', default='0.0.0.0', help='Host to bind to')
@click.option('--port', default=8080, type=int, help='Port to bind to')
@click.option('--capacity', default=10000, type=int, help='Cache capacity')
@click.option('--ttl', default=3600, type=int, help='Default TTL in seconds')
@click.option('--eviction', default='lru', type=click.Choice(['lru', 'lfu', 'fifo']), help='Eviction policy')
@click.option('--partitions', default=1, type=int, help='Number of partitions (1 for no partitioning)')
@click.option('--config', type=click.Path(exists=True), help='Config file path')
def main(host, port, capacity, ttl, eviction, partitions, config):
    """Start LRU Cache REST API server"""
    global cache
    
    # Load config from file if provided
    if config:
        with open(config, 'r') as f:
            cfg = yaml.safe_load(f)
            cache_cfg = cfg.get('cache', {})
            api_cfg = cfg.get('api', {})
            
            capacity = cache_cfg.get('capacity', capacity)
            ttl = cache_cfg.get('ttl_seconds', ttl)
            eviction = cache_cfg.get('eviction', {}).get('policy', eviction)
            host = api_cfg.get('host', host)
            port = api_cfg.get('port', port)
    
    # Create cache configuration
    cache_config = CacheConfig(
        capacity=capacity if partitions == 1 else capacity // partitions,
        ttl_seconds=ttl,
        eviction_policy=EvictionPolicy(eviction)
    )
    
    # Create cache instance
    if partitions > 1:
        cache = PartitionedLRUCache(
            partitions=partitions,
            capacity_per_partition=capacity // partitions,
            config=cache_config
        )
    else:
        cache = LRUCache(cache_config)
    
    # Start server
    print(f"Starting LRU Cache Server")
    print(f"  Host: {host}:{port}")
    print(f"  Capacity: {capacity}")
    print(f"  TTL: {ttl}s")
    print(f"  Eviction: {eviction}")
    print(f"  Partitions: {partitions}")
    
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()