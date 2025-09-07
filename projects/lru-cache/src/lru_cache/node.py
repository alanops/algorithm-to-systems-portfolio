from typing import Any, Optional
import time


class Node:
    """Node in the doubly linked list for LRU cache"""
    
    __slots__ = ['key', 'value', 'prev', 'next', 'timestamp', 'frequency', 'size']
    
    def __init__(self, key: str, value: Any, ttl_seconds: Optional[int] = None):
        self.key = key
        self.value = value
        self.prev: Optional[Node] = None
        self.next: Optional[Node] = None
        self.timestamp = time.time()
        self.frequency = 1  # For LFU policy
        
        # Calculate size for memory tracking
        self.size = self._calculate_size(value)
        
        # Set expiration if TTL provided
        if ttl_seconds:
            self.expiry = self.timestamp + ttl_seconds
        else:
            self.expiry = None
            
    def _calculate_size(self, value: Any) -> int:
        """Estimate memory size of value"""
        # Simplified size calculation
        if isinstance(value, str):
            return len(value)
        elif isinstance(value, (int, float)):
            return 8
        elif isinstance(value, dict):
            return sum(self._calculate_size(k) + self._calculate_size(v) 
                      for k, v in value.items())
        elif isinstance(value, list):
            return sum(self._calculate_size(item) for item in value)
        else:
            # Default size for unknown types
            return 64
            
    def is_expired(self) -> bool:
        """Check if node has expired"""
        if self.expiry is None:
            return False
        return time.time() > self.expiry
        
    def access(self):
        """Update access statistics"""
        self.timestamp = time.time()
        self.frequency += 1
        
    def __repr__(self):
        return f"Node(key={self.key}, freq={self.frequency})"