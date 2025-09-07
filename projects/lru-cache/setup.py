from setuptools import setup, find_packages

setup(
    name="lru-cache-service",
    version="1.0.0",
    description="High-performance thread-safe LRU cache with REST API",
    author="Alan",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    install_requires=[
        "fastapi>=0.100.0",
        "uvicorn>=0.23.0",
        "pydantic>=2.0",
        "prometheus-client>=0.17.0",
        "click>=8.0",
        "pyyaml>=6.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0",
            "pytest-cov>=4.0",
            "pytest-asyncio>=0.21.0",
            "pytest-benchmark>=4.0",
            "httpx>=0.24.0",
            "black>=22.0",
            "flake8>=5.0",
        ]
    },
    entry_points={
        "console_scripts": [
            "lru-cache-server=lru_cache.server:main",
            "lru-cache-cli=lru_cache.cli:main",
        ],
    },
    python_requires=">=3.8",
)