import threading
import time
from typing import Any, Optional, Dict, List, Tuple, Callable
from collections import OrderedDict
import heapq
import hashlib

from .config import CacheConfig, EvictionPolicy
from .node import Node
from .ttl import TTLManager
from .stats import CacheStats


class DoublyLinkedList:
    """Doubly linked list for maintaining LRU order"""
    
    def __init__(self):
        self.head = Node("__head__", None)
        self.tail = Node("__tail__", None)
        self.head.next = self.tail
        self.tail.prev = self.head
        self.size = 0
        
    def add_to_end(self, node: Node):
        """Add node to the end (most recently used)"""
        prev_node = self.tail.prev
        prev_node.next = node
        node.prev = prev_node
        node.next = self.tail
        self.tail.prev = node
        self.size += 1
        
    def remove_node(self, node: Node):
        """Remove node from list"""
        if node.prev and node.next:
            node.prev.next = node.next
            node.next.prev = node.prev
            node.prev = None
            node.next = None
            self.size -= 1
            
    def move_to_end(self, node: Node):
        """Move node to end (mark as recently used)"""
        self.remove_node(node)
        self.add_to_end(node)
        
    def remove_from_beginning(self) -> Optional[Node]:
        """Remove least recently used node"""
        if self.head.next == self.tail:
            return None
        node = self.head.next
        self.remove_node(node)
        return node
        
    def get_all_nodes(self) -> List[Node]:
        """Get all nodes in order"""
        nodes = []
        current = self.head.next
        while current != self.tail:
            nodes.append(current)
            current = current.next
        return nodes


class LRUCache:
    """Thread-safe LRU cache implementation"""
    
    def __init__(self, config: CacheConfig):
        config.validate()
        self.config = config
        
        # Core data structures
        self.cache: Dict[str, Node] = {}
        self.dll = DoublyLinkedList()
        self.lock = threading.RLock()
        
        # Stats tracking
        self.stats = CacheStats()
        
        # TTL management
        if config.ttl_seconds:
            self.ttl_manager = TTLManager(self, config.ttl_seconds)
            self.ttl_manager.start()
        else:
            self.ttl_manager = None
            
        # Write-behind buffer
        if config.write_behind_delay:
            self.write_buffer: Dict[str, Tuple[Any, float]] = {}
            self._start_write_behind_thread()
            
        # Memory tracking
        self.current_memory = 0
        
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        start_time = time.perf_counter()
        
        with self.lock:
            if key not in self.cache:
                self.stats.record_miss()
                return None
                
            node = self.cache[key]
            
            # Check expiration
            if node.is_expired():
                self._remove_node(node)
                self.stats.record_miss()
                return None
                
            # Update access order
            if self.config.eviction_policy == EvictionPolicy.LRU:
                self.dll.move_to_end(node)
            node.access()
            
            self.stats.record_hit(time.perf_counter() - start_time)
            return node.value
            
    def put(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Put value in cache"""
        start_time = time.perf_counter()
        
        # Use provided TTL or default
        ttl_seconds = ttl or self.config.ttl_seconds
        
        with self.lock:
            if key in self.cache:
                # Update existing
                node = self.cache[key]
                old_size = node.size
                node.value = value
                node.size = node._calculate_size(value)
                self.current_memory += (node.size - old_size)
                
                if self.config.eviction_policy == EvictionPolicy.LRU:
                    self.dll.move_to_end(node)
                node.access()
            else:
                # Add new
                node = Node(key, value, ttl_seconds)
                self.cache[key] = node
                self.dll.add_to_end(node)
                self.current_memory += node.size
                
                # Evict if necessary
                while len(self.cache) > self.config.capacity:
                    self._evict()
                    
            self.stats.record_put(time.perf_counter() - start_time)
            
            # Write-through
            if self.config.write_through:
                self.config.write_through(key, value)
                
            # Write-behind
            if self.config.write_behind_delay:
                self.write_buffer[key] = (value, time.time())
                
    def delete(self, key: str) -> bool:
        """Delete key from cache"""
        with self.lock:
            if key not in self.cache:
                return False
                
            node = self.cache[key]
            self._remove_node(node)
            self.stats.record_delete()
            return True
            
    def put_many(self, items: Dict[str, Any]) -> None:
        """Batch put operation"""
        for key, value in items.items():
            self.put(key, value)
            
    def get_many(self, keys: List[str]) -> Dict[str, Any]:
        """Batch get operation"""
        result = {}
        for key in keys:
            value = self.get(key)
            if value is not None:
                result[key] = value
        return result
        
    def clear(self) -> None:
        """Clear all cache entries"""
        with self.lock:
            self.cache.clear()
            self.dll = DoublyLinkedList()
            self.current_memory = 0
            self.stats.record_clear()
            
    def size(self) -> int:
        """Get current cache size"""
        return len(self.cache)
        
    def get_stats(self) -> dict:
        """Get cache statistics"""
        return self.stats.to_dict()
        
    def _remove_node(self, node: Node) -> None:
        """Remove node from cache (internal)"""
        self.dll.remove_node(node)
        del self.cache[node.key]
        self.current_memory -= node.size
        
    def _evict(self) -> None:
        """Evict items based on policy"""
        if self.config.eviction_policy == EvictionPolicy.LRU:
            # Remove least recently used
            node = self.dll.remove_from_beginning()
            if node:
                del self.cache[node.key]
                self.current_memory -= node.size
                self.stats.record_eviction()
                
        elif self.config.eviction_policy == EvictionPolicy.LFU:
            # Remove least frequently used
            min_node = min(self.cache.values(), key=lambda n: n.frequency)
            self._remove_node(min_node)
            self.stats.record_eviction()
            
        elif self.config.eviction_policy == EvictionPolicy.FIFO:
            # Remove oldest by insertion time
            oldest_node = min(self.cache.values(), key=lambda n: n.timestamp)
            self._remove_node(oldest_node)
            self.stats.record_eviction()
            
    def _start_write_behind_thread(self):
        """Start write-behind processing thread"""
        def write_behind_loop():
            while True:
                time.sleep(self.config.write_behind_delay)
                
                with self.lock:
                    current_time = time.time()
                    to_write = []
                    
                    for key, (value, timestamp) in list(self.write_buffer.items()):
                        if current_time - timestamp >= self.config.write_behind_delay:
                            to_write.append((key, value))
                            del self.write_buffer[key]
                            
                # Write outside lock
                if self.config.write_through:
                    for key, value in to_write:
                        try:
                            self.config.write_through(key, value)
                        except Exception as e:
                            print(f"Write-behind failed for {key}: {e}")
                            
        thread = threading.Thread(target=write_behind_loop, daemon=True)
        thread.start()
        
    def warm_up(self, data: Dict[str, Any]) -> None:
        """Pre-populate cache with data"""
        for key, value in data.items():
            self.put(key, value)
            
    def snapshot(self) -> Dict[str, Any]:
        """Create cache snapshot"""
        with self.lock:
            return {node.key: node.value for node in self.dll.get_all_nodes()
                   if not node.is_expired()}
            
    def restore(self, snapshot: Dict[str, Any]) -> None:
        """Restore from snapshot"""
        self.clear()
        self.warm_up(snapshot)


class PartitionedLRUCache:
    """Partitioned LRU cache to reduce lock contention"""
    
    def __init__(self, partitions: int = 16, capacity_per_partition: int = 1000,
                 config: Optional[CacheConfig] = None):
        self.partitions = partitions
        
        # Create partition configs
        if config:
            partition_config = CacheConfig(
                capacity=capacity_per_partition,
                ttl_seconds=config.ttl_seconds,
                eviction_policy=config.eviction_policy,
                enable_metrics=False  # Aggregate at top level
            )
        else:
            partition_config = CacheConfig(capacity=capacity_per_partition)
            
        # Create partitions
        self.caches = [LRUCache(partition_config) for _ in range(partitions)]
        self.stats = CacheStats()
        
    def _get_partition(self, key: str) -> int:
        """Get partition index for key"""
        hash_val = int(hashlib.md5(key.encode()).hexdigest(), 16)
        return hash_val % self.partitions
        
    def get(self, key: str) -> Optional[Any]:
        """Get from appropriate partition"""
        partition = self._get_partition(key)
        return self.caches[partition].get(key)
        
    def put(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Put to appropriate partition"""
        partition = self._get_partition(key)
        self.caches[partition].put(key, value, ttl)
        
    def delete(self, key: str) -> bool:
        """Delete from appropriate partition"""
        partition = self._get_partition(key)
        return self.caches[partition].delete(key)
        
    def get_stats(self) -> dict:
        """Aggregate stats from all partitions"""
        total_stats = CacheStats()
        
        for cache in self.caches:
            cache_stats = cache.get_stats()
            total_stats.hits += cache_stats["hits"]
            total_stats.misses += cache_stats["misses"]
            total_stats.puts += cache_stats["puts"]
            total_stats.deletes += cache_stats["deletes"]
            total_stats.evictions += cache_stats["evictions"]
            
        return total_stats.to_dict()
        
    def clear(self) -> None:
        """Clear all partitions"""
        for cache in self.caches:
            cache.clear()
            
    def size(self) -> int:
        """Total size across partitions"""
        return sum(cache.size() for cache in self.caches)