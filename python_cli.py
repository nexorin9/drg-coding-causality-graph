#!/usr/bin/env python3
"""DRG编码因果图谱 Python CLI 便捷入口

直接运行此脚本，无需安装即可调用 DRG 分析引擎。
将 src/python/ 添加到 sys.path，然后调用 dr_g_causal.cli.main()。

用法:
    python python_cli.py --original 'J18.9;I10' --modified 'J18.8;I10'
    python python_cli.py --batch data/sample_records.json --json
    python python_cli.py --help
"""

from __future__ import annotations

import sys
from pathlib import Path


def setup_path() -> None:
    """将 src/python/ 添加到 sys.path 以便直接导入 dr_g_causal"""
    # 获取当前脚本所在目录（项目根目录）
    script_dir = Path(__file__).parent.resolve()

    # src/python 目录
    src_python = script_dir / "src" / "python"

    if src_python.exists() and str(src_python) not in sys.path:
        sys.path.insert(0, str(src_python))


def main() -> int:
    """主入口函数"""
    setup_path()

    # 导入 cli 模块（此时 sys.path 已包含 src/python）
    from dr_g_causal.cli import main as cli_main

    return cli_main()


if __name__ == "__main__":
    sys.exit(main())
