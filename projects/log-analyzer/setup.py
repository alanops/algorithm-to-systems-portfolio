from setuptools import setup, find_packages

setup(
    name="log-analyzer",
    version="1.0.0",
    description="Real-time log analysis using sliding window algorithm",
    author="Alan",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    install_requires=[
        "click>=8.0",
        "pyyaml>=6.0",
        "requests>=2.28",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0",
            "pytest-cov>=4.0",
            "pytest-benchmark>=4.0",
            "black>=22.0",
            "flake8>=5.0",
        ]
    },
    entry_points={
        "console_scripts": [
            "log-analyzer=log_analyzer.cli:main",
        ],
    },
    python_requires=">=3.8",
)