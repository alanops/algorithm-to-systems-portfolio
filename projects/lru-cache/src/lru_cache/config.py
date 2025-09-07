from dataclasses import dataclass
from enum import Enum
from typing import Optional, Callable, Any


class EvictionPolicy(Enum):
    LRU = "lru"  # Least Recently Used
    LFU = "lfu"  # Least Frequently Used  
    FIFO = "fifo"  # First In First Out


@dataclass
class CacheConfig:
    """Configuration for LRU Cache"""
    
    # Capacity
    capacity: int = 10000
    
    # TTL
    ttl_seconds: Optional[int] = None
    
    # Eviction
    eviction_policy: EvictionPolicy = EvictionPolicy.LRU
    eviction_batch_size: int = 100
    
    # Thread pool
    num_workers: int = 4
    
    # Write policies
    write_through: Optional[Callable[[str, Any], None]] = None
    write_behind_delay: Optional[int] = None
    
    # Monitoring
    enable_metrics: bool = True
    metrics_interval: int = 60  # seconds
    
    # Persistence
    enable_snapshots: bool = False
    snapshot_interval: int = 300  # seconds
    snapshot_path: str = "/tmp/lru_cache"
    
    # Alerts
    low_hit_rate_threshold: float = 0.7
    high_eviction_rate_threshold: float = 0.1
    
    def validate(self):
        """Validate configuration"""
        if self.capacity <= 0:
            raise ValueError("Capacity must be positive")
            
        if self.ttl_seconds is not None and self.ttl_seconds <= 0:
            raise ValueError("TTL must be positive")
            
        if self.eviction_batch_size <= 0:
            raise ValueError("Eviction batch size must be positive")
            
        if self.eviction_batch_size > self.capacity:
            raise ValueError("Eviction batch size cannot exceed capacity")
            
        if not 0 <= self.low_hit_rate_threshold <= 1:
            raise ValueError("Hit rate threshold must be between 0 and 1")
            
        if not 0 <= self.high_eviction_rate_threshold <= 1:
            raise ValueError("Eviction rate threshold must be between 0 and 1")