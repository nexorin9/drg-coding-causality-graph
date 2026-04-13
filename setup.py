"""DRG编码因果图谱 Python 包安装配置。

将 dr_g_causal 包安装为命令行工具 drg-causal。
"""

from setuptools import setup, find_packages
from pathlib import Path

# 读取 README
readme_file = Path(__file__).parent / "README.md"
long_description = ""
if readme_file.exists():
    long_description = readme_file.read_text(encoding="utf-8")

# 读取版本号
version_file = Path(__file__).parent / "src" / "python" / "dr_g_causal" / "__version__.py"
version = "0.1.0"
if version_file.exists():
    exec(open(version_file, encoding="utf-8").read())

setup(
    name="drg-causal",
    version=version,
    description="DRG编码因果图谱与变更风险预测系统",
    long_description=long_description,
    long_description_content_type="text/markdown",
    author="DRG Causal Team",
    author_email="drg-causal@example.com",
    url="https://github.com/example/drg-coding-causality-graph",
    packages=find_packages(where="src/python"),
    package_dir={"": "src/python"},
    python_requires=">=3.10",
    install_requires=[
        "pyyaml>=6.0",
    ],
    extras_require={
        "cli": [
            "click>=8.0",
            "rich>=13.0",
        ],
        "dev": [
            "pytest>=7.0",
            "pytest-cov>=4.0",
        ],
        "api": [
            "fastapi>=0.100.0",
            "uvicorn>=0.20.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "drg-causal=dr_g_causal.cli:main",
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Healthcare Industry",
        "Topic :: Scientific/Engineering :: Medical Science Apps.",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
    ],
    keywords="drg healthcare medical coding risk-analysis causal-graph",
    project_urls={
        "Documentation": "https://github.com/example/drg-coding-causality-graph#readme",
        "Source": "https://github.com/example/drg-coding-causality-graph",
        "Tracker": "https://github.com/example/drg-coding-causality-graph/issues",
    },
)