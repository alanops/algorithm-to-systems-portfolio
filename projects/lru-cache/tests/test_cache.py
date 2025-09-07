import pytest
import time
import threading
from concurrent.futures import ThreadPoolExecutor

from lru_cache import LRUCache, CacheConfig, PartitionedLRUCache
from lru_cache.config import EvictionPolicy


class TestBasicOperations:
    def test_get_put(self):
        config = CacheConfig(capacity=3)
        cache = LRUCache(config)
        
        # Test put and get
        cache.put("key1", "value1")
        assert cache.get("key1") == "value1"
        
        # Test miss
        assert cache.get("nonexistent") is None
        
    def test_update_existing(self):
        config = CacheConfig(capacity=3)
        cache = LRUCache(config)
        
        cache.put("key1", "value1")
        cache.put("key1", "updated")
        assert cache.get("key1") == "updated"
        assert cache.size() == 1
        
    def test_delete(self):
        config = CacheConfig(capacity=3)
        cache = LRUCache(config)
        
        cache.put("key1", "value1")
        assert cache.delete("key1") is True
        assert cache.get("key1") is None
        assert cache.delete("key1") is False
        
    def test_clear(self):
        config = CacheConfig(capacity=3)
        cache = LRUCache(config)
        
        cache.put("key1", "value1")
        cache.put("key2", "value2")
        cache.clear()
        
        assert cache.size() == 0
        assert cache.get("key1") is None
        assert cache.get("key2") is None


class TestEvictionPolicies:
    def test_lru_eviction(self):
        config = CacheConfig(capacity=3, eviction_policy=EvictionPolicy.LRU)
        cache = LRUCache(config)
        
        # Fill cache
        cache.put("a", 1)
        cache.put("b", 2)
        cache.put("c", 3)
        
        # Access 'a' to make it recently used
        cache.get("a")
        
        # Add new item, should evict 'b' (least recently used)
        cache.put("d", 4)
        
        assert cache.get("a") == 1
        assert cache.get("b") is None  # Evicted
        assert cache.get("c") == 3
        assert cache.get("d") == 4
        
    def test_lfu_eviction(self):
        config = CacheConfig(capacity=3, eviction_policy=EvictionPolicy.LFU)
        cache = LRUCache(config)
        
        # Fill cache
        cache.put("a", 1)
        cache.put("b", 2)
        cache.put("c", 3)
        
        # Access 'a' and 'b' multiple times
        cache.get("a")
        cache.get("a")
        cache.get("b")
        
        # 'c' has lowest frequency (1), should be evicted
        cache.put("d", 4)
        
        assert cache.get("a") == 1
        assert cache.get("b") == 2
        assert cache.get("c") is None  # Evicted
        assert cache.get("d") == 4
        
    def test_fifo_eviction(self):
        config = CacheConfig(capacity=3, eviction_policy=EvictionPolicy.FIFO)
        cache = LRUCache(config)
        
        # Fill cache with timestamps
        cache.put("a", 1)
        time.sleep(0.01)
        cache.put("b", 2)
        time.sleep(0.01)
        cache.put("c", 3)
        
        # 'a' was inserted first, should be evicted
        cache.put("d", 4)
        
        assert cache.get("a") is None  # Evicted
        assert cache.get("b") == 2
        assert cache.get("c") == 3
        assert cache.get("d") == 4


class TestTTL:
    def test_ttl_expiration(self):
        config = CacheConfig(capacity=10, ttl_seconds=1)
        cache = LRUCache(config)
        
        cache.put("key1", "value1")
        assert cache.get("key1") == "value1"
        
        # Wait for expiration
        time.sleep(1.1)
        assert cache.get("key1") is None
        
    def test_custom_ttl(self):
        config = CacheConfig(capacity=10, ttl_seconds=10)
        cache = LRUCache(config)
        
        # Use custom TTL
        cache.put("key1", "value1", ttl=1)
        cache.put("key2", "value2")  # Uses default TTL
        
        time.sleep(1.1)
        
        assert cache.get("key1") is None  # Expired
        assert cache.get("key2") == "value2"  # Still valid


class TestBatchOperations:
    def test_batch_put(self):
        config = CacheConfig(capacity=10)
        cache = LRUCache(config)
        
        items = {
            "key1": "value1",
            "key2": "value2",
            "key3": "value3"
        }
        
        cache.put_many(items)
        
        for key, value in items.items():
            assert cache.get(key) == value
            
    def test_batch_get(self):
        config = CacheConfig(capacity=10)
        cache = LRUCache(config)
        
        cache.put("key1", "value1")
        cache.put("key2", "value2")
        
        results = cache.get_many(["key1", "key2", "key3"])
        
        assert results == {
            "key1": "value1",
            "key2": "value2"
        }


class TestThreadSafety:
    def test_concurrent_operations(self):
        config = CacheConfig(capacity=1000)
        cache = LRUCache(config)
        
        def worker(worker_id):
            for i in range(100):
                key = f"worker{worker_id}_key{i}"
                cache.put(key, i)
                value = cache.get(key)
                assert value == i or value is None  # Might be evicted
                
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(worker, i) for i in range(10)]
            for future in futures:
                future.result()
                
        # Check cache is in valid state
        assert cache.size() <= config.capacity
        
    def test_concurrent_lru_ordering(self):
        config = CacheConfig(capacity=100, eviction_policy=EvictionPolicy.LRU)
        cache = LRUCache(config)
        
        # Pre-fill cache
        for i in range(100):
            cache.put(f"key{i}", i)
            
        def access_keys():
            for _ in range(50):
                # Access first 50 keys
                for i in range(50):
                    cache.get(f"key{i}")
                    
        # Run concurrent accesses
        threads = []
        for _ in range(5):
            t = threading.Thread(target=access_keys)
            threads.append(t)
            t.start()
            
        for t in threads:
            t.join()
            
        # Add new items - should evict keys 50-99
        for i in range(100, 110):
            cache.put(f"key{i}", i)
            
        # First 50 keys should still be present (were accessed)
        for i in range(50):
            assert cache.get(f"key{i}") is not None
            
        # Keys 50-59 should be evicted
        for i in range(50, 60):
            assert cache.get(f"key{i}") is None


class TestPartitionedCache:
    def test_basic_operations(self):
        cache = PartitionedLRUCache(partitions=4, capacity_per_partition=25)
        
        # Test operations
        cache.put("key1", "value1")
        assert cache.get("key1") == "value1"
        
        assert cache.delete("key1") is True
        assert cache.get("key1") is None
        
    def test_even_distribution(self):
        cache = PartitionedLRUCache(partitions=4, capacity_per_partition=250)
        
        # Add 1000 items
        for i in range(1000):
            cache.put(f"key{i}", i)
            
        # Check distribution (should be roughly even)
        partition_sizes = [c.size() for c in cache.caches]
        
        # Each partition should have roughly 250 items
        for size in partition_sizes:
            assert 200 <= size <= 300  # Allow some variance
            
    def test_stats_aggregation(self):
        cache = PartitionedLRUCache(partitions=4, capacity_per_partition=25)
        
        # Generate some activity
        for i in range(100):
            cache.put(f"key{i}", i)
            
        for i in range(50):
            cache.get(f"key{i}")
            
        for i in range(50, 100):
            cache.get(f"key{i}")  # These might miss due to eviction
            
        stats = cache.get_stats()
        assert stats["hits"] > 0
        assert stats["misses"] >= 0
        assert stats["puts"] == 100


class TestMemoryTracking:
    def test_memory_calculation(self):
        config = CacheConfig(capacity=10)
        cache = LRUCache(config)
        
        # Test different data types
        cache.put("string", "a" * 100)
        cache.put("int", 42)
        cache.put("float", 3.14)
        cache.put("dict", {"key": "value", "nested": {"a": 1}})
        cache.put("list", [1, 2, 3, 4, 5])
        
        assert cache.current_memory > 0
        
        # Memory should decrease after deletion
        initial_memory = cache.current_memory
        cache.delete("string")
        assert cache.current_memory < initial_memory


class TestStats:
    def test_hit_rate(self):
        config = CacheConfig(capacity=10)
        cache = LRUCache(config)
        
        cache.put("key1", "value1")
        
        # Generate hits and misses
        for _ in range(7):
            cache.get("key1")  # Hit
            
        for _ in range(3):
            cache.get("missing")  # Miss
            
        stats = cache.get_stats()
        assert stats["hits"] == 7
        assert stats["misses"] == 3
        assert abs(stats["hit_rate"] - 0.7) < 0.01
        
    def test_eviction_rate(self):
        config = CacheConfig(capacity=3)
        cache = LRUCache(config)
        
        # Add 10 items to cache with capacity 3
        for i in range(10):
            cache.put(f"key{i}", i)
            
        stats = cache.get_stats()
        assert stats["puts"] == 10
        assert stats["evictions"] == 7  # 10 puts - 3 capacity
        assert abs(stats["eviction_rate"] - 0.7) < 0.01