# Data Structures Pattern

## Overview

Efficient data structures are the foundation of performant systems. The right choice can mean the difference between O(n) and O(1) operations.

## Key Data Structures for DevOps

### 1. LRU Cache (Least Recently Used)
- **Structure**: HashMap + Doubly Linked List
- **Use Cases**: In-memory caching, database connection pools
- **Time Complexity**: O(1) get/put

### 2. Trie (Prefix Tree)
- **Structure**: Tree with character nodes
- **Use Cases**: Feature flags, routing tables, autocomplete
- **Time Complexity**: O(k) where k is key length

### 3. Priority Queue (Heap)
- **Structure**: Binary heap
- **Use Cases**: Task scheduling, rate limiting
- **Time Complexity**: O(log n) insert/extract

### 4. Ring Buffer
- **Structure**: Fixed-size circular array
- **Use Cases**: Log buffers, metrics collection
- **Time Complexity**: O(1) append

## Implementation Tips

1. **Thread Safety**: Always consider concurrent access
2. **Memory Bounds**: Set limits to prevent OOM
3. **Eviction Policies**: LRU, LFU, FIFO, TTL
4. **Monitoring**: Track hit rates, evictions

## Example: LRU Cache

```python
class LRUNode:
    def __init__(self, key, val):
        self.key = key
        self.val = val
        self.prev = None
        self.next = None

class LRUCache:
    def __init__(self, capacity):
        self.capacity = capacity
        self.cache = {}  # key -> node
        self.head = LRUNode(0, 0)  # dummy
        self.tail = LRUNode(0, 0)  # dummy
        self.head.next = self.tail
        self.tail.prev = self.head
        
    def get(self, key):
        if key in self.cache:
            node = self.cache[key]
            self._remove(node)
            self._add(node)
            return node.val
        return None
        
    def put(self, key, val):
        if key in self.cache:
            self._remove(self.cache[key])
        
        node = LRUNode(key, val)
        self._add(node)
        self.cache[key] = node
        
        if len(self.cache) > self.capacity:
            lru = self.head.next
            self._remove(lru)
            del self.cache[lru.key]
```

## Real-world Projects
- [LRU Cache Service](../../projects/lru-cache/) - Production-ready caching
- [Feature Flags](../../projects/feature-flags/) - Trie-based feature management