import threading
import time
import heapq
from typing import TYPE_CHECKING, Tuple, List

if TYPE_CHECKING:
    from .cache import LRUCache


class TTLManager:
    """Manages TTL expiration for cache entries"""
    
    def __init__(self, cache: "LRUCache", default_ttl: int):
        self.cache = cache
        self.default_ttl = default_ttl
        self.expiry_heap: List[Tuple[float, str]] = []
        self.heap_lock = threading.Lock()
        self.running = False
        self.thread = None
        
    def start(self):
        """Start TTL expiration thread"""
        self.running = True
        self.thread = threading.Thread(target=self._expiration_loop, daemon=True)
        self.thread.start()
        
    def stop(self):
        """Stop TTL expiration thread"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=1)
            
    def add_expiration(self, key: str, expiry_time: float):
        """Add key to expiration tracking"""
        with self.heap_lock:
            heapq.heappush(self.expiry_heap, (expiry_time, key))
            
    def _expiration_loop(self):
        """Main expiration checking loop"""
        while self.running:
            try:
                current_time = time.time()
                expired_keys = []
                
                # Find all expired keys
                with self.heap_lock:
                    while self.expiry_heap and self.expiry_heap[0][0] <= current_time:
                        expiry_time, key = heapq.heappop(self.expiry_heap)
                        expired_keys.append(key)
                        
                # Delete expired keys
                for key in expired_keys:
                    with self.cache.lock:
                        if key in self.cache.cache:
                            node = self.cache.cache[key]
                            if node.is_expired():
                                self.cache._remove_node(node)
                                self.cache.stats.record_ttl_expiration()
                                
                # Sleep briefly
                time.sleep(0.1)
                
            except Exception as e:
                print(f"TTL expiration error: {e}")
                time.sleep(1)
                
    def rebuild_heap(self):
        """Rebuild expiry heap from cache (for snapshots)"""
        with self.heap_lock:
            self.expiry_heap.clear()
            
            with self.cache.lock:
                for key, node in self.cache.cache.items():
                    if node.expiry:
                        heapq.heappush(self.expiry_heap, (node.expiry, key))