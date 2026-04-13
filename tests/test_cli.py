"""CLI 集成测试。

测试 drg-causal 命令行工具的各个功能。
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest


# 测试环境配置
TEST_RULES_PATH = Path(__file__).parent.parent / "data" / "drg_rules_sample.yaml"
TEST_DATA_PATH = Path(__file__).parent.parent / "data" / "sample_records.json"


def run_drg_causal(args, check=False):
    """运行 drg-causal 命令的辅助函数。

    Args:
        args: 命令行参数列表
        check: 是否检查返回码

    Returns:
        subprocess.CompletedProcess 结果
    """
    # 使用 python -m dr_g_causal.cli 方式运行，确保能找到模块
    cmd = [sys.executable, "-m", "dr_g_causal.cli"] + args
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(Path(__file__).parent.parent),
    )
    if check and result.returncode != 0:
        print(f"STDOUT: {result.stdout}")
        print(f"STDERR: {result.stderr}")
    return result


class TestCLI:
    """CLI 功能测试类。"""

    def test_version(self):
        """测试 --version 参数。"""
        result = run_drg_causal(["--version"])
        assert result.returncode == 0
        assert "drg-causal" in result.stdout.lower() or "0.1.0" in result.stdout

    def test_help(self):
        """测试 --help 参数。"""
        result = run_drg_causal(["--help"])
        assert result.returncode == 0
        assert result.stdout is not None
        assert "DRG" in result.stdout
        assert "--original" in result.stdout
        assert "--modified" in result.stdout
        assert "--batch" in result.stdout
        assert "--json" in result.stdout

    def test_single_query(self):
        """测试单病例查询功能。"""
        result = run_drg_causal([
            "--original", "J18.9;I10",
            "--modified", "J18.8;I10",
            "--rules", str(TEST_RULES_PATH),
        ])
        assert result.returncode == 0
        assert result.stdout is not None
        # Rich output 格式检查
        assert "编码信息" in result.stdout or "DRG" in result.stdout
        assert "J18.9" in result.stdout
        assert "J18.8" in result.stdout

    def test_single_query_verbose(self):
        """测试单病例查询详细输出模式。"""
        result = run_drg_causal([
            "--original", "J18.9;31.1",
            "--modified", "J18.9;31.2",
            "--rules", str(TEST_RULES_PATH),
            "-v",
        ])
        assert result.returncode == 0
        assert result.stdout is not None
        assert "高杠杆编码" in result.stdout

    def test_single_query_json(self):
        """测试单病例查询 JSON 输出模式。"""
        result = run_drg_causal([
            "--original", "J18.9;I10",
            "--modified", "J18.8;I10",
            "--rules", str(TEST_RULES_PATH),
            "--json",
        ])
        assert result.returncode == 0
        assert result.stdout is not None
        # 验证 JSON 格式有效
        data = json.loads(result.stdout)
        assert "original_codes" in data
        assert "modified_codes" in data
        assert data["original_codes"] == "J18.9;I10"
        assert data["modified_codes"] == "J18.8;I10"

    def test_missing_required_args(self):
        """测试缺少必需参数时的错误处理。"""
        result = run_drg_causal([])
        assert result.returncode != 0
        assert result.stderr is not None
        assert "error" in result.stderr.lower() or "必须" in result.stderr

    def test_conflicting_args(self):
        """测试同时使用单病例和批量参数时的错误处理。"""
        result = run_drg_causal([
            "--original", "J18.9",
            "--modified", "J18.8",
            "--batch", str(TEST_DATA_PATH),
        ])
        assert result.returncode != 0

    def test_rules_not_found(self):
        """测试规则文件不存在时的错误处理。"""
        result = run_drg_causal([
            "--original", "J18.9",
            "--modified", "J18.8",
            "--rules", "/nonexistent/path/rules.yaml",
        ])
        assert result.returncode != 0
        assert result.stderr is not None
        assert "不存在" in result.stderr or "not found" in result.stderr.lower()


class TestCLIBatch:
    """CLI 批量处理测试类。"""

    def test_batch_missing_file(self):
        """测试批量文件不存在时的错误处理。"""
        result = run_drg_causal([
            "--batch", "/nonexistent/batch.json",
            "--rules", str(TEST_RULES_PATH),
        ])
        # 返回码非0表示处理失败
        assert result.returncode != 0


class TestCLIPythonImport:
    """CLI Python 模块导入测试。"""

    def test_cli_module_import(self):
        """测试 CLI 模块可以正常导入。"""
        from dr_g_causal import cli
        assert hasattr(cli, "main")
        assert hasattr(cli, "build_parser")

    def test_parser_build(self):
        """测试参数解析器构建。"""
        from dr_g_causal.cli import build_parser
        parser = build_parser()
        # 测试 --help 解析（不实际执行help显示）
        assert parser is not None
        # 测试默认规则路径获取
        from dr_g_causal.cli import get_default_rules_path
        default_path = get_default_rules_path()
        assert default_path is not None

    def test_load_rules(self):
        """测试规则加载功能。"""
        from dr_g_causal.cli import load_rules
        engine = load_rules(str(TEST_RULES_PATH))
        assert engine is not None
        assert engine.rules_loaded

    def test_query_single_case(self):
        """测试单病例查询函数。"""
        from dr_g_causal.cli import query_single_case, load_rules
        engine = load_rules(str(TEST_RULES_PATH))
        result = query_single_case(
            "J18.9;I10",
            "J18.8;I10",
            engine,
            json_output=True,
        )
        assert result is not None
        assert "original_codes" in result
        assert "risk_score" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])