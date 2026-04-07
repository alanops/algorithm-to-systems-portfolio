# Algorithm-to-Systems Portfolio

> Turning algorithmic patterns into production-ready DevOps tools

> Status: Active

## 🎯 Overview

This portfolio demonstrates how classic computer science algorithms solve real-world infrastructure and DevOps challenges. Each project transforms a fundamental pattern into a practical, tested, and deployable system.

## 🗺️ Navigation

### Core Patterns
- [**Sliding Window**](./patterns/sliding-window/) → Real-time stream processing
- [**Two Pointers**](./patterns/two-pointers/) → Efficient data manipulation
- [**Graphs**](./patterns/graphs/) → Dependency management & visualization
- [**Dynamic Programming**](./patterns/dynamic-programming/) → Optimization problems
- [**Data Structures**](./patterns/data-structures/) → Efficient storage & retrieval

### Production Projects

| Project | Pattern | Use Case | Status |
|---------|---------|----------|--------|
| [**Log Analyzer**](./projects/log-analyzer/) | Sliding Window | Real-time error rate detection | ✅ Ready |
| [**Rate Limiter**](./projects/rate-limiter/) | Token Bucket | API rate limiting middleware | ✅ Ready |
| [**LRU Cache**](./projects/lru-cache/) | Doubly Linked List + HashMap | In-memory caching service | ✅ Ready |
| [**Dependency Visualizer**](./projects/dep-visualizer/) | Topological Sort | Build order & circular dep detection | 🚧 In Progress |
| [**Feature Flags**](./projects/feature-flags/) | Trie | Hierarchical feature management | 🚧 In Progress |

## 🚀 Quick Start

### Install All Projects
```bash
make install-all
```

### Run Example: Log Analyzer
```bash
cd projects/log-analyzer
pip install -e .
log-analyzer --window 60s --threshold 0.05 /var/log/nginx/access.log
```

### Run Example: Rate Limiter
```bash
cd projects/rate-limiter
npm install
npm run example
```

## 🏗️ Architecture

Each project follows a consistent structure:
```
project/
├── src/           # Core implementation
├── tests/         # Unit & integration tests
├── examples/      # Usage examples
├── benchmarks/    # Performance testing
├── docker/        # Container setup
└── README.md      # Documentation
```

## 📊 Performance Benchmarks

| Project | Throughput | Latency (p99) | Memory |
|---------|------------|---------------|---------|
| Log Analyzer | 1M logs/sec | < 10ms | 128MB |
| Rate Limiter | 100K req/sec | < 1ms | 64MB |
| LRU Cache | 500K ops/sec | < 0.5ms | Configurable |

## 🧪 Testing

All projects include comprehensive test suites:
```bash
# Run all tests
make test-all

# Run with coverage
make coverage

# Run load tests
make load-test
```

## 🐳 Docker Support

Every project is containerized:
```bash
# Build all images
make docker-build-all

# Run services
docker-compose up
```

## 📚 Learning Path

1. **Start with patterns**: Understand the core algorithm
2. **Explore projects**: See real-world applications
3. **Run examples**: Get hands-on experience
4. **Check benchmarks**: Understand performance characteristics
5. **Read tests**: Learn edge cases and guarantees

## 🎓 Interview Prep

Each pattern includes:
- Common interview questions
- Implementation tips
- Time/space complexity analysis
- Real-world applications

## 🤝 Contributing

Feel free to:
- Suggest new patterns/projects
- Report bugs
- Submit PRs for improvements
- Add more use cases

## 📄 License

MIT - Use freely in your own projects!

---

**Built for DevOps engineers who think in systems, not just syntax.**