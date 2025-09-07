#!/usr/bin/env python3
"""
Demo script showing LRU cache capabilities
"""

import time
import random
import threading
from datetime import datetime

from lru_cache import LRUCache, CacheConfig, PartitionedLRUCache
from lru_cache.config import EvictionPolicy


def basic_usage_demo():
    """Demonstrate basic cache operations"""
    print("=== Basic Usage Demo ===\n")
    
    # Create cache with 5 item capacity
    config = CacheConfig(capacity=5, ttl_seconds=10)
    cache = LRUCache(config)
    
    # Put some items
    print("Adding items to cache:")
    for i in range(5):
        key = f"user:{i}"
        value = {"id": i, "name": f"User {i}", "active": True}
        cache.put(key, value)
        print(f"  Added {key}")
    
    print(f"\nCache size: {cache.size()}/{config.capacity}")
    
    # Get items
    print("\nRetrieving items:")
    for i in [0, 2, 4, 10]:  # 10 doesn't exist
        key = f"user:{i}"
        value = cache.get(key)
        print(f"  {key}: {value}")
    
    # Add more items (causes eviction)
    print("\nAdding more items (will trigger eviction):")
    for i in range(5, 8):
        key = f"user:{i}"
        value = {"id": i, "name": f"User {i}"}
        cache.put(key, value)
        print(f"  Added {key}")
    
    # Check what was evicted (LRU policy)
    print("\nChecking which items were evicted:")
    for i in range(8):
        key = f"user:{i}"
        exists = cache.get(key) is not None
        print(f"  {key}: {'exists' if exists else 'evicted'}")
    
    # Show stats
    stats = cache.get_stats()
    print(f"\nCache Statistics:")
    print(f"  Hits: {stats['hits']}")
    print(f"  Misses: {stats['misses']}")
    print(f"  Hit rate: {stats['hit_rate']:.2%}")
    print(f"  Evictions: {stats['evictions']}")


def ttl_demo():
    """Demonstrate TTL functionality"""
    print("\n\n=== TTL Demo ===\n")
    
    config = CacheConfig(capacity=10, ttl_seconds=2)
    cache = LRUCache(config)
    
    # Add items with different TTLs
    cache.put("short_lived", "expires in 1 second", ttl=1)
    cache.put("medium_lived", "expires in 2 seconds")  # Uses default
    cache.put("long_lived", "expires in 5 seconds", ttl=5)
    
    print("Added items with different TTLs:")
    print("  short_lived: TTL=1s")
    print("  medium_lived: TTL=2s (default)")
    print("  long_lived: TTL=5s")
    
    # Check items over time
    for i in range(6):
        print(f"\nAfter {i} seconds:")
        for key in ["short_lived", "medium_lived", "long_lived"]:
            value = cache.get(key)
            status = "alive" if value else "expired"
            print(f"  {key}: {status}")
        time.sleep(1)


def eviction_policy_demo():
    """Compare different eviction policies"""
    print("\n\n=== Eviction Policy Demo ===\n")
    
    for policy in [EvictionPolicy.LRU, EvictionPolicy.LFU, EvictionPolicy.FIFO]:
        print(f"\n{policy.value.upper()} Policy:")
        
        config = CacheConfig(capacity=3, eviction_policy=policy)
        cache = LRUCache(config)
        
        # Add initial items
        cache.put("a", 1)
        time.sleep(0.01)  # Ensure different timestamps
        cache.put("b", 2)
        time.sleep(0.01)
        cache.put("c", 3)
        
        # Access pattern
        if policy == EvictionPolicy.LRU:
            cache.get("a")  # Make 'a' recently used
            cache.get("a")
            print("  Accessed 'a' twice")
        elif policy == EvictionPolicy.LFU:
            cache.get("a")  # Increase frequency
            cache.get("a")
            cache.get("b")
            print("  Accessed: a(2x), b(1x), c(0x)")
        
        # Add new item
        cache.put("d", 4)
        print("  Added 'd', triggering eviction")
        
        # Check what was evicted
        print("  Remaining items:", end="")
        for key in ["a", "b", "c", "d"]:
            if cache.get(key) is not None:
                print(f" {key}", end="")
        print()


def performance_demo():
    """Demonstrate cache performance"""
    print("\n\n=== Performance Demo ===\n")
    
    # Single cache vs partitioned cache
    sizes = [1000, 10000]
    
    for size in sizes:
        print(f"\nTesting with {size:,} operations:")
        
        # Single cache
        config = CacheConfig(capacity=size // 10)
        single_cache = LRUCache(config)
        
        start = time.perf_counter()
        for i in range(size):
            key = f"key{random.randint(0, size//2)}"
            if random.random() < 0.8:  # 80% reads
                single_cache.get(key)
            else:  # 20% writes
                single_cache.put(key, i)
        single_time = time.perf_counter() - start
        
        # Partitioned cache
        partitioned_cache = PartitionedLRUCache(
            partitions=16, 
            capacity_per_partition=size // 160
        )
        
        start = time.perf_counter()
        for i in range(size):
            key = f"key{random.randint(0, size//2)}"
            if random.random() < 0.8:
                partitioned_cache.get(key)
            else:
                partitioned_cache.put(key, i)
        partitioned_time = time.perf_counter() - start
        
        # Results
        print(f"  Single cache: {single_time:.3f}s ({size/single_time:,.0f} ops/sec)")
        print(f"  Partitioned:  {partitioned_time:.3f}s ({size/partitioned_time:,.0f} ops/sec)")
        print(f"  Speedup: {single_time/partitioned_time:.2f}x")
        
        # Stats
        single_stats = single_cache.get_stats()
        part_stats = partitioned_cache.get_stats()
        print(f"  Hit rates: Single={single_stats['hit_rate']:.2%}, "
              f"Partitioned={part_stats['hit_rate']:.2%}")


def real_world_example():
    """Real-world usage example: User session cache"""
    print("\n\n=== Real-World Example: Session Cache ===\n")
    
    # Session cache with 1 hour TTL
    config = CacheConfig(
        capacity=10000,
        ttl_seconds=3600,  # 1 hour
        eviction_policy=EvictionPolicy.LRU
    )
    cache = LRUCache(config)
    
    # Simulate user sessions
    print("Simulating user session management...")
    
    # Login users
    for user_id in range(5):
        session_id = f"sess_{user_id}_{int(time.time())}"
        session_data = {
            "user_id": user_id,
            "username": f"user{user_id}",
            "roles": ["user", "premium"] if user_id % 2 else ["user"],
            "login_time": datetime.now().isoformat(),
            "last_activity": datetime.now().isoformat()
        }
        cache.put(session_id, session_data)
        print(f"  User {user_id} logged in: {session_id}")
    
    # Simulate activity
    print("\nSimulating user activity...")
    session_ids = [f"sess_{i}_{int(time.time())}" for i in range(5)]
    
    for _ in range(10):
        # Random user activity
        session_id = random.choice(session_ids)
        session = cache.get(session_id)
        if session:
            session["last_activity"] = datetime.now().isoformat()
            cache.put(session_id, session)
            print(f"  Activity from user {session['user_id']}")
        time.sleep(0.1)
    
    # Check sessions
    print("\nActive sessions:")
    for sid in session_ids:
        session = cache.get(sid)
        if session:
            print(f"  User {session['user_id']}: last active at {session['last_activity']}")


def decorator_example():
    """Example using cache as a decorator"""
    print("\n\n=== Decorator Example: Expensive Function Cache ===\n")
    
    config = CacheConfig(capacity=100, ttl_seconds=60)
    cache = LRUCache(config)
    
    def memoize(func):
        """Cache decorator"""
        def wrapper(*args, **kwargs):
            # Create cache key from function name and arguments
            key = f"{func.__name__}:{args}:{kwargs}"
            
            # Check cache
            result = cache.get(key)
            if result is not None:
                print(f"  Cache HIT for {func.__name__}{args}")
                return result
            
            # Compute and cache
            print(f"  Cache MISS for {func.__name__}{args} - computing...")
            result = func(*args, **kwargs)
            cache.put(key, result)
            return result
        return wrapper
    
    @memoize
    def expensive_computation(n):
        """Simulate expensive computation"""
        time.sleep(0.5)  # Simulate work
        return sum(i ** 2 for i in range(n))
    
    print("Computing expensive_computation(100):")
    result1 = expensive_computation(100)
    print(f"  Result: {result1}")
    
    print("\nComputing expensive_computation(100) again:")
    result2 = expensive_computation(100)
    print(f"  Result: {result2}")
    
    print("\nComputing expensive_computation(200):")
    result3 = expensive_computation(200)
    print(f"  Result: {result3}")
    
    # Show cache stats
    stats = cache.get_stats()
    print(f"\nCache performance:")
    print(f"  Hit rate: {stats['hit_rate']:.2%}")
    print(f"  Saved time: ~{stats['hits'] * 0.5:.1f} seconds")


if __name__ == "__main__":
    print("LRU Cache Demo")
    print("=" * 50)
    
    # Run all demos
    basic_usage_demo()
    ttl_demo()
    eviction_policy_demo()
    performance_demo()
    real_world_example()
    decorator_example()
    
    print("\n" + "=" * 50)
    print("Demo complete!")