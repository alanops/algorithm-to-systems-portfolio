# Sliding Window Pattern

## Overview

The sliding window pattern is used to perform operations on a specific window of elements in an array or stream, typically to find subarrays that satisfy certain conditions.

## Key Characteristics
- **Fixed or Variable Size**: Window can have fixed size (e.g., last 60 seconds) or variable (e.g., until condition met)
- **Efficiency**: O(n) instead of O(n²) for many problems
- **Real-time Processing**: Perfect for streaming data

## Common Use Cases
1. **Log Analysis**: Error rate in last N minutes
2. **Network Monitoring**: Bandwidth usage over time windows
3. **Rate Limiting**: Requests per time window
4. **Moving Averages**: Stock prices, metrics

## Implementation Pattern

```python
def sliding_window_fixed(data, window_size):
    window = deque()
    for item in data:
        window.append(item)
        if len(window) > window_size:
            window.popleft()
        # Process window
        yield process(window)

def sliding_window_time_based(events, window_duration):
    window = deque()
    for event in events:
        # Remove old events
        while window and event.timestamp - window[0].timestamp > window_duration:
            window.popleft()
        window.append(event)
        yield process(window)
```

## Time Complexity
- **Fixed Size**: O(n) where n is data size
- **Time-based**: O(n) amortized (each element enters/exits once)

## Space Complexity
- O(k) where k is window size

## Interview Tips
1. Clarify if window is fixed or variable
2. Consider using deque for O(1) operations
3. Handle edge cases (empty data, window > data size)
4. Think about what to output (every step? only when full?)

## Real-world Project
See [Log Analyzer](../../projects/log-analyzer/) for production implementation.