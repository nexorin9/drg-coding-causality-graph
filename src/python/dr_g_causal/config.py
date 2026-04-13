"""默认配置和配置加载器。"""

import os
from pathlib import Path
from typing import Any

# 尝试导入 python-dotenv
try:
    from dotenv import load_dotenv
    DOTENV_AVAILABLE = True
except ImportError:
    DOTENV_AVAILABLE = False

DEFAULT_CONFIG: dict[str, Any] = {
    "data_dir": str(Path(__file__).parent.parent.parent.parent / "data"),
    "rules_path": str(Path(__file__).parent.parent.parent.parent / "data" / "drg_rules_sample.yaml"),
    "log_level": "INFO",
    "risk_thresholds": {
        "high": 7,
        "medium": 4,
    },
    "cache": {
        "max_size": 10000,
        "ttl_seconds": 3600,
    },
    "batch": {
        "concurrency": 5,
        "max_records": 100000,
    },
    "api": {
        "host": "0.0.0.0",
        "port": 8000,
        "cors_origins": ["http://localhost:3000"],
    },
}


def load_config(config_path: str | None = None) -> dict[str, Any]:
    """
    加载配置。优先从环境变量和配置文件读取，否则使用默认值。

    Args:
        config_path: 可选的配置文件路径（暂未实现YAML加载）

    Returns:
        配置字典
    """
    # 尝试从 .env 文件加载环境变量
    if DOTENV_AVAILABLE:
        env_path = Path(__file__).parent.parent.parent.parent / ".env"
        if env_path.exists():
            load_dotenv(env_path)

    config = DEFAULT_CONFIG.copy()

    # 从环境变量覆盖
    if log_level := os.getenv("DRG_LOG_LEVEL"):
        config["log_level"] = log_level

    if rules_path := os.getenv("DRG_RULES_PATH"):
        config["rules_path"] = rules_path

    if data_dir := os.getenv("DRG_DATA_DIR"):
        config["data_dir"] = data_dir

    if api_port := os.getenv("DRG_API_PORT"):
        config["api"]["port"] = int(api_port)

    if api_key := os.getenv("DRG_API_KEY"):
        config["api"]["api_key"] = api_key

    return config
