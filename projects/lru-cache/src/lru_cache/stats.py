import time
from dataclasses import dataclass, field
from typing import List
import threading


@dataclass
class CacheStats:
    """Statistics tracking for cache operations"""
    
    # Counters
    hits: int = 0
    misses: int = 0
    puts: int = 0
    deletes: int = 0
    evictions: int = 0
    ttl_expirations: int = 0
    clears: int = 0
    
    # Latency tracking (in seconds)
    get_latencies: List[float] = field(default_factory=list)
    put_latencies: List[float] = field(default_factory=list)
    
    # Timing
    start_time: float = field(default_factory=time.time)
    
    # Thread safety
    lock: threading.Lock = field(default_factory=threading.Lock)
    
    def record_hit(self, latency: float):
        """Record cache hit"""
        with self.lock:
            self.hits += 1
            self.get_latencies.append(latency)
            # Keep only last 1000 samples
            if len(self.get_latencies) > 1000:
                self.get_latencies.pop(0)
                
    def record_miss(self):
        """Record cache miss"""
        with self.lock:
            self.misses += 1
            
    def record_put(self, latency: float):
        """Record put operation"""
        with self.lock:
            self.puts += 1
            self.put_latencies.append(latency)
            if len(self.put_latencies) > 1000:
                self.put_latencies.pop(0)
                
    def record_delete(self):
        """Record delete operation"""
        with self.lock:
            self.deletes += 1
            
    def record_eviction(self):
        """Record eviction"""
        with self.lock:
            self.evictions += 1
            
    def record_ttl_expiration(self):
        """Record TTL expiration"""
        with self.lock:
            self.ttl_expirations += 1
            
    def record_clear(self):
        """Record clear operation"""
        with self.lock:
            self.clears += 1
            
    @property
    def total_requests(self) -> int:
        """Total get requests"""
        return self.hits + self.misses
        
    @property
    def hit_rate(self) -> float:
        """Calculate hit rate"""
        total = self.total_requests
        if total == 0:
            return 0.0
        return self.hits / total
        
    @property
    def eviction_rate(self) -> float:
        """Calculate eviction rate"""
        if self.puts == 0:
            return 0.0
        return self.evictions / self.puts
        
    def get_latency_percentile(self, percentile: float, operation: str = "get") -> float:
        """Get latency percentile"""
        with self.lock:
            latencies = self.get_latencies if operation == "get" else self.put_latencies
            if not latencies:
                return 0.0
                
            sorted_latencies = sorted(latencies)
            index = int(len(sorted_latencies) * percentile)
            return sorted_latencies[min(index, len(sorted_latencies) - 1)]
            
    def to_dict(self) -> dict:
        """Export stats as dictionary"""
        with self.lock:
            uptime = time.time() - self.start_time
            
            return {
                "hits": self.hits,
                "misses": self.misses,
                "total_requests": self.total_requests,
                "hit_rate": self.hit_rate,
                "puts": self.puts,
                "deletes": self.deletes,
                "evictions": self.evictions,
                "eviction_rate": self.eviction_rate,
                "ttl_expirations": self.ttl_expirations,
                "clears": self.clears,
                "uptime_seconds": uptime,
                "requests_per_second": self.total_requests / uptime if uptime > 0 else 0,
                "latency_ms": {
                    "get": {
                        "p50": self.get_latency_percentile(0.5) * 1000,
                        "p95": self.get_latency_percentile(0.95) * 1000,
                        "p99": self.get_latency_percentile(0.99) * 1000,
                    },
                    "put": {
                        "p50": self.get_latency_percentile(0.5, "put") * 1000,
                        "p95": self.get_latency_percentile(0.95, "put") * 1000,
                        "p99": self.get_latency_percentile(0.99, "put") * 1000,
                    }
                }
            }
            
    def reset(self):
        """Reset all statistics"""
        with self.lock:
            self.hits = 0
            self.misses = 0
            self.puts = 0
            self.deletes = 0
            self.evictions = 0
            self.ttl_expirations = 0
            self.clears = 0
            self.get_latencies.clear()
            self.put_latencies.clear()
            self.start_time = time.time()