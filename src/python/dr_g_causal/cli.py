"""DRG编码因果图谱 CLI 接口。

命令行工具，用于查询 DRG 编码变更风险。
支持单病例查询和批量文件处理。
"""

from __future__ import annotations

import argparse
import json
import sys
import os
from pathlib import Path
from typing import Any

from dr_g_causal import __version__
from dr_g_causal.causal_graph_engine import CausalGraphEngine
from dr_g_causal.data_loader import DataLoader, MedicalRecord
from dr_g_causal.enumeration_engine import (
    EnumerationEngine,
    ChangeType,
    LeverageCode,
    PathDiff,
    get_cache_manager,
)
from dr_g_causal.risk_scorer import RiskScorer, RiskLevel, RiskScoreResult

# Rich imports
from rich.console import Console
from rich.table import Table
from rich.tree import Tree
from rich.panel import Panel
from rich.progress import Progress, BarColumn, TextColumn, MofNCompleteColumn
from rich.text import Text
from rich.live import Live
from rich.style import Style

# 获取 Console 实例 - Rich 会自动检测是否需要彩色输出
def _get_console() -> Console:
    """获取 Rich Console 实例，自动适应管道模式。"""
    return Console()


# 为了向后兼容，保留全局 _console 但让 Rich 自动检测
_console = Console()  # Rich 会自动检测 stdout.isatty() 来决定是否使用颜色


def build_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器。

    Returns:
        ArgumentParser 实例
    """
    parser = argparse.ArgumentParser(
        prog="drg-causal",
        description="DRG编码因果图谱与变更风险预测系统",
        epilog="使用 --original 和 --modified 查询单个编码对的变更风险，"
               "或使用 --batch 处理批量文件。",
    )

    # 添加子命令解析器
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # 版本信息
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    # 单病例查询参数
    parser.add_argument(
        "--original",
        type=str,
        help="原始编码（格式：主诊断,其他诊断;手术1,手术2）",
    )

    parser.add_argument(
        "--modified",
        type=str,
        help="修改后编码（格式：主诊断,其他诊断;手术1,手术2）",
    )

    # 批量处理参数
    parser.add_argument(
        "--batch",
        type=str,
        help="批量 CSV/JSON 文件路径",
    )

    # 输出格式参数
    parser.add_argument(
        "--json",
        action="store_true",
        help="输出 JSON 格式结果",
    )

    # DRG 规则文件路径
    parser.add_argument(
        "--rules",
        type=str,
        default="",
        help="DRG 规则 YAML 文件路径",
    )

    # 详细输出模式
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="详细输出模式",
    )

    # 静默输出模式
    parser.add_argument(
        "--quiet",
        "-q",
        action="store_true",
        help="静默模式，只输出最终风险等级和分数",
    )

    # 模拟数据开关
    parser.add_argument(
        "--simulate",
        action="store_true",
        help="使用模拟数据进行查询",
    )

    # 年龄参数（用于模拟数据）
    parser.add_argument(
        "--age",
        type=int,
        default=0,
        help="患者年龄（用于模拟数据）",
    )

    # 性别参数（用于模拟数据）
    parser.add_argument(
        "--gender",
        type=str,
        default="",
        help="患者性别（用于模拟数据）",
    )

    # Cache 子命令
    cache_parser = subparsers.add_parser("cache", help="缓存管理命令")
    cache_parser.add_argument("--stats", action="store_true", help="显示缓存统计信息")
    cache_parser.add_argument("--clear", action="store_true", help="清空缓存")

    return parser


def get_default_rules_path() -> Path:
    """获取默认的 DRG 规则文件路径。

    Returns:
        规则文件路径
    """
    # 尝试多个可能的路径
    possible_paths = [
        Path("data/drg_rules_sample.yaml"),
        Path(__file__).parent.parent.parent / "data" / "drg_rules_sample.yaml",
        Path(__file__).parent.parent.parent.parent / "data" / "drg_rules_sample.yaml",
    ]

    for path in possible_paths:
        if path.exists():
            return path

    # 返回第一个路径（即使不存在）
    return possible_paths[0]


def _get_risk_color(level: RiskLevel) -> str:
    """获取风险等级对应的颜色。

    Args:
        level: 风险等级

    Returns:
        颜色名称
    """
    colors = {
        RiskLevel.HIGH: "red",
        RiskLevel.MEDIUM: "yellow",
        RiskLevel.LOW: "green",
    }
    return colors.get(level, "white")


def _get_risk_emoji(level: RiskLevel) -> str:
    """获取风险等级对应的emoji。

    Args:
        level: 风险等级

    Returns:
        emoji 字符
    """
    emojis = {
        RiskLevel.HIGH: "🔴",
        RiskLevel.MEDIUM: "🟡",
        RiskLevel.LOW: "🟢",
    }
    return emojis.get(level, "⚪")


def risk_panel(risk_result: RiskScoreResult, quiet: bool = False) -> Panel:
    """生成风险评分仪表盘。

    Args:
        risk_result: 风险评分结果
        quiet: 是否静默模式

    Returns:
        Rich Panel 对象
    """
    level = risk_result.level
    color = _get_risk_color(level)
    emoji = _get_risk_emoji(level)

    # 构建风险评分条
    score_bar = ""
    bar_length = 20
    filled = int((risk_result.score / 10) * bar_length)
    score_bar = "█" * filled + "░" * (bar_length - filled)

    # 风险等级描述
    level_desc = {"high": "高风险", "medium": "中风险", "low": "低风险"}.get(level.value, "未知")

    # 构建面板内容
    if quiet:
        # 静默模式：简洁输出
        content = f"{emoji} {level_desc} (分数: {risk_result.score:.1f}/10)"
    else:
        # 完整模式
        content = []
        content.append(f"[bold]风险等级:[/bold] [{color}]{emoji} {level_desc}[/{color}]")
        content.append(f"[bold]风险分数:[/bold] [{color}]{score_bar}[/{color}] {risk_result.score:.1f}/10")
        content.append(f"[bold]历史不利变化概率:[/bold] {risk_result.historical_prob:.1%}")
        content.append(f"[bold]不利DRG变化:[/bold] {'是' if risk_result.adverse_drg_change else '否'}")

        # 添加变更类型
        change_desc = {
            "drg_changed": "DRG分组发生变化",
            "adrg_changed": "ADRG分组发生变化",
            "path_changed": "分组路径发生变化",
            "no_change": "无变化",
        }.get(risk_result.change_type, risk_result.change_type)
        content.append(f"[bold]变更类型:[/bold] {change_desc}")

        content = "\n".join(content)

    return Panel(
        content,
        title="DRG编码变更风险评估",
        border_style=color,
        padding=(1, 2),
    )


def leverage_codes_table(leverage_codes: list[LeverageCode], verbose: bool = False) -> Table | None:
    """生成高杠杆编码表格。

    Args:
        leverage_codes: 高杠杆编码列表
        verbose: 是否详细输出

    Returns:
        Rich Table 对象，如果列表为空则返回 None
    """
    if not leverage_codes:
        return None

    table = Table(
        title="高杠杆编码列表",
        show_header=True,
        header_style="bold magenta",
        border_style="cyan",
    )

    table.add_column("类型", style="cyan", width=8)
    table.add_column("编码", style="yellow", width=12)
    table.add_column("变更", style="green", width=8)
    table.add_column("影响分数", justify="right", width=10)
    if verbose:
        table.add_column("描述", style="white")
    else:
        # 非verbose模式下，描述列宽自适应
        table.add_column("说明", style="white")

    for lc in leverage_codes:
        type_str = "诊断" if lc.code_type == "diagnosis" else "手术"
        change_str = {"added": "新增", "removed": "删除", "modified": "修改"}.get(lc.change_type, lc.change_type)

        # 根据变更类型设置颜色
        change_color = {"added": "green", "removed": "red", "modified": "yellow"}.get(lc.change_type, "white")

        impact_bar = "●" * int(lc.impact_score * 5) + "○" * (5 - int(lc.impact_score * 5))

        if verbose:
            row = [type_str, lc.code, f"[{change_color}]{change_str}[/{change_color}]", f"{impact_bar} {lc.impact_score:.2f}", lc.description]
        else:
            # 简短描述
            short_desc = lc.description[:30] + "..." if len(lc.description) > 30 else lc.description
            row = [type_str, lc.code, f"[{change_color}]{change_str}[/{change_color}]", f"{impact_bar} {lc.impact_score:.2f}", short_desc]

        table.add_row(*row)

    return table


def path_diff_tree(path_diff: PathDiff, original_path: Any = None, modified_path: Any = None) -> Tree:
    """生成分组路径差异树状图。

    Args:
        path_diff: 路径差异
        original_path: 原始分组路径
        modified_path: 修改后分组路径

    Returns:
        Rich Tree 对象
    """
    tree = Tree(
        "📊 分组路径变化",
        guide_style="cyan",
        highlight_style="cyan",
    )

    # MDC 变化
    if path_diff.mdc_changed:
        tree.add(f"[red]✗ MDC（主要诊断大类）已变化[/red]")
    else:
        tree.add(f"[green]✓ MDC（主要诊断大类）无变化[/green]")

    # ADRG 变化
    if path_diff.adrg_changed:
        tree.add(f"[red]✗ ADRG（相邻诊断相关组）已变化[/red]")
    else:
        tree.add(f"[green]✓ ADRG（相邻诊断相关组）无变化[/green]")

    # DRG 变化
    if path_diff.drg_changed:
        orig_drg = original_path.final_drg if original_path else "N/A"
        mod_drg = modified_path.final_drg if modified_path else "N/A"
        tree.add(f"[red]✗ DRG（诊断相关组）已变化: {orig_drg} → {mod_drg}[/red]")
    else:
        tree.add(f"[green]✓ DRG（诊断相关组）无变化[/green]")

    # 条件变化详情
    if path_diff.condition_changes:
        condition_branch = tree.add("[yellow]⚡ 条件变化详情[/yellow]")
        for i, change in enumerate(path_diff.condition_changes, 1):
            change_info = f"#{i}: {change.get('segment_from', '')} → {change.get('segment_to', '')}"
            condition_branch.add(f"[white]{change_info}[/white]")
            orig_cond = change.get('original_condition', 'N/A')
            mod_cond = change.get('modified_condition', 'N/A')
            condition_branch.add(f"  原始条件: {orig_cond}")
            condition_branch.add(f"  新条件: {mod_cond}")

    return tree


def batch_summary_table(
    total: int,
    high: int,
    medium: int,
    low: int,
) -> Table:
    """生成批量处理汇总表格。

    Args:
        total: 总记录数
        high: 高风险数量
        medium: 中风险数量
        low: 低风险数量

    Returns:
        Rich Table 对象
    """
    table = Table(
        title="批量处理风险汇总",
        show_header=False,
        border_style="cyan",
        padding=(1, 2),
    )

    table.add_column("指标", style="bold cyan", width=20)
    table.add_column("数值", justify="right", style="white", width=10)
    table.add_column("占比", justify="right", style="white", width=10)

    # 添加数据行
    table.add_row("总记录数", str(total), "100%")

    if total > 0:
        high_pct = high / total * 100
        medium_pct = medium / total * 100
        low_pct = low / total * 100
    else:
        high_pct = medium_pct = low_pct = 0

    # 高风险行
    high_style = "red" if high > 0 else "green"
    table.add_row(
        f"[{high_style}]🔴 高风险[/{high_style}]",
        f"[{high_style}]{high}[/{high_style}]",
        f"[{high_style}]{high_pct:.1f}%[/{high_style}]"
    )

    # 中风险行
    medium_style = "yellow" if medium > 0 else "green"
    table.add_row(
        f"[{medium_style}]🟡 中风险[/{medium_style}]",
        f"[{medium_style}]{medium}[/{medium_style}]",
        f"[{medium_style}]{medium_pct:.1f}%[/{medium_style}]"
    )

    # 低风险行
    low_style = "green"
    table.add_row(
        f"[{low_style}]🟢 低风险[/{low_style}]",
        f"[{low_style}]{low}[/{low_style}]",
        f"[{low_style}]{low_pct:.1f}%[/{low_style}]"
    )

    return table


def load_rules(rules_path: str | None = None) -> CausalGraphEngine:
    """加载 DRG 规则。

    Args:
        rules_path: 规则文件路径，如果为 None 则使用默认路径

    Returns:
        CausalGraphEngine 实例

    Raises:
        FileNotFoundError: 规则文件不存在
    """
    if rules_path:
        path = Path(rules_path)
    else:
        path = get_default_rules_path()

    if not path.exists():
        raise FileNotFoundError(f"DRG 规则文件不存在: {path}")

    engine = CausalGraphEngine()
    engine.load_rules_from_yaml(path)
    return engine


def query_single_case(
    original_codes: str,
    modified_codes: str,
    engine: CausalGraphEngine,
    age: int = 0,
    gender: str = "",
    json_output: bool = False,
    verbose: bool = False,
    quiet: bool = False,
) -> dict[str, Any] | None:
    """查询单个编码对的变更风险。

    Args:
        original_codes: 原始编码
        modified_codes: 修改后编码
        engine: 因果图谱引擎
        age: 年龄
        gender: 性别
        json_output: 是否输出 JSON 格式
        verbose: 是否详细输出

    Returns:
        查询结果字典，或 None（如果出错）
    """
    try:
        # 初始化引擎
        enum_engine = EnumerationEngine(engine)
        risk_scorer = RiskScorer()

        # 检测变更
        change_result = enum_engine.detect_change(
            original_codes,
            modified_codes,
            age=age,
            gender=gender,
        )

        # 计算风险评分
        # 构造一个模拟的 MedicalRecord 用于评分
        mock_record = MedicalRecord(
            record_id="CLI_QUERY",
            main_diagnosis=original_codes.split(";")[0].split(",")[0],
            age=age,
            gender=gender,
        )

        risk_result = risk_scorer.calculate(mock_record, change_result)

        if json_output:
            # 构建因果图谱快照
            causal_graph_snapshot = _build_causal_graph_snapshot(
                engine, change_result, original_codes, modified_codes
            )

            return {
                "original_codes": original_codes,
                "modified_codes": modified_codes,
                "change_detected": change_result.changed,
                "change_type": change_result.change_type.value,
                "risk_score": risk_result.to_dict(),
                "leverage_codes": [lc.to_dict() for lc in change_result.leverage_codes],
                "causal_graph_snapshot": causal_graph_snapshot,
            }
        else:
            # Rich 彩色输出
            # 使用统一的 console 对象，自动检测是否管道输出

            # 标题面板
            title_panel = Panel(
                f"[bold cyan]原始编码:[/bold cyan] {original_codes}\n"
                f"[bold cyan]修改后编码:[/bold cyan] {modified_codes}\n"
                f"[bold cyan]变更检测:[/bold cyan] {'[green]是[/green]' if change_result.changed else '[red]否[/red]'}\n"
                f"[bold cyan]变更类型:[/bold cyan] {change_result.change_type.value}",
                title="📋 编码信息",
                border_style="cyan",
                padding=(1, 2),
            )
            _console.print(title_panel)

            # 风险评分仪表盘
            _console.print(risk_panel(risk_result, quiet=quiet))

            # 静默模式只输出关键信息
            if quiet:
                _console.print()
                return None

            # 分组路径变化树状图（仅 verbose 模式）
            if verbose and change_result.path_diff:
                _console.print(path_diff_tree(change_result.path_diff, change_result.original_path, change_result.modified_path))

            # 高杠杆编码表格
            if change_result.leverage_codes:
                leverage_table = leverage_codes_table(change_result.leverage_codes, verbose=verbose)
                if leverage_table:
                    _console.print(leverage_table)

            # 解释文本
            if risk_result.explanation:
                _console.print(Panel(
                    risk_result.explanation,
                    title="📝 风险说明",
                    border_style="blue",
                    padding=(1, 2),
                ))

            _console.print()
            return None

    except Exception as e:
        print(f"错误: {e}", file=sys.stderr)
        return None


def process_batch_file(
    file_path: str,
    engine: CausalGraphEngine,
    json_output: bool = False,
    verbose: bool = False,
    quiet: bool = False,
) -> dict[str, Any] | None:
    """批量处理文件。

    Args:
        file_path: 文件路径
        engine: 因果图谱引擎
        json_output: 是否输出 JSON 格式
        verbose: 是否详细输出
        quiet: 是否静默模式

    Returns:
        批量处理结果字典，或 None（如果出错）
    """
    try:
        path = Path(file_path)
        if not path.exists():
            _console.print(f"[red]错误: 文件不存在: {file_path}[/red]")
            return None

        # 加载数据
        loader = DataLoader()
        if path.suffix.lower() == ".json":
            records = loader.load_json(path)
        elif path.suffix.lower() == ".csv":
            records = loader.load_csv(path)
        else:
            _console.print(f"[red]错误: 不支持的文件格式: {path.suffix}[/red]")
            return None

        if not records:
            _console.print("[yellow]警告: 文件中没有有效的病案记录[/yellow]")
            return None

        # 处理每条记录
        enum_engine = EnumerationEngine(engine)
        risk_scorer = RiskScorer()

        results = []
        high_risk_count = 0
        medium_risk_count = 0
        low_risk_count = 0

        # 进度显示
        if verbose and not quiet:
            progress = Progress(
                TextColumn("[progress.description]{task.description}"),
                BarColumn(bar_width=40),
                TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
                MofNCompleteColumn(),
                console=_console,
            )
            task = progress.add_task("[cyan]处理中...", total=len(records))

        for i, record in enumerate(records):
            if verbose and not quiet:
                progress.update(task, advance=1, description=f"[cyan]处理: {record.record_id}")
            elif verbose and quiet:
                _console.print(f"处理记录 {i + 1}/{len(records)}: {record.record_id}")

            # 构造编码字符串
            all_diags = [record.main_diagnosis] + record.other_diagnoses
            orig_codes = ",".join(all_diags)
            if record.procedures:
                orig_codes += ";" + ",".join(record.procedures)

            # 由于批量文件不提供 original/modified 对比，
            # 这里仅演示如何处理（实际使用时需要对比数据）
            # 模拟一个 modified_codes（实际应从文件读取）
            mod_codes = orig_codes  # 无变更的对比

            change_result = enum_engine.detect_change(
                orig_codes,
                mod_codes,
                age=record.age,
                gender=record.gender,
            )

            risk_result = risk_scorer.calculate(record, change_result)

            if risk_result.level == RiskLevel.HIGH:
                high_risk_count += 1
            elif risk_result.level == RiskLevel.MEDIUM:
                medium_risk_count += 1
            else:
                low_risk_count += 1

            results.append({
                "record_id": record.record_id,
                "risk_score": risk_result.to_dict(),
            })

        # 关闭进度条
        if verbose and not quiet:
            progress.stop()

        # 输出结果
        if json_output:
            return {
                "total_records": len(records),
                "high_risk_count": high_risk_count,
                "medium_risk_count": medium_risk_count,
                "low_risk_count": low_risk_count,
                "results": results,
            }
        else:
            # Rich 批量汇总表格
            _console.print()
            _console.print(batch_summary_table(len(records), high_risk_count, medium_risk_count, low_risk_count))
            _console.print()
            return None

    except Exception as e:
        _console.print(f"[red]错误: {e}[/red]")
        return None


def _build_causal_graph_snapshot(
    engine: CausalGraphEngine,
    change_result: "ChangeDetectionResult",
    original_codes: str,
    modified_codes: str,
) -> dict[str, Any]:
    """构建因果图谱快照。

    Args:
        engine: 因果图谱引擎
        change_result: 变更检测结果
        original_codes: 原始编码
        modified_codes: 修改后编码

    Returns:
        因果图谱快照字典
    """
    from dr_g_causal.enumeration_engine import ChangeDetectionResult
    from dr_g_causal.causal_graph_engine import CausalGraphNode, NodeType

    nodes = []
    edges = []
    node_ids = set()

    def add_node(node: CausalGraphNode) -> None:
        """添加节点（去重）"""
        if node.node_id not in node_ids:
            node_ids.add(node.node_id)
            nodes.append({
                "node_id": node.node_id,
                "code": node.code,
                "description": node.description,
                "node_type": node.node_type.value,
                "attributes": node.attributes,
            })

    def add_edge(from_node: CausalGraphNode, to_node: CausalGraphNode, condition: str) -> None:
        """添加边"""
        edges.append({
            "id": f"{from_node.node_id}_to_{to_node.node_id}",
            "from_node": from_node.node_id,
            "to_node": to_node.node_id,
            "condition": condition,
            "description": f"{from_node.code} -> {to_node.code}",
        })

    # 从原始路径添加节点和边
    if change_result.original_path and change_result.original_path.segments:
        for seg in change_result.original_path.segments:
            add_node(seg.from_node)
            add_node(seg.to_node)
            add_edge(seg.from_node, seg.to_node, seg.edge.condition if seg.edge else "")

    # 从修改后路径添加节点和边
    if change_result.modified_path and change_result.modified_path.segments:
        for seg in change_result.modified_path.segments:
            add_node(seg.from_node)
            add_node(seg.to_node)
            add_edge(seg.from_node, seg.to_node, seg.edge.condition if seg.edge else "")

    # 解析编码字符串，添加编码节点
    def parse_and_add_codes(codes_str: str, is_original: bool) -> None:
        """解析编码字符串并添加为节点"""
        if not codes_str:
            return
        parts = codes_str.split(";")
        diag_part = parts[0] if parts else ""
        proc_part = parts[1] if len(parts) > 1 else ""

        for i, code in enumerate(diag_part.split(",")):
            code = code.strip()
            if not code:
                continue
            node_type = "diagnosis"
            node_id = f"{node_type}_{code}"
            if node_id not in node_ids:
                node_ids.add(node_id)
                nodes.append({
                    "node_id": node_id,
                    "code": code,
                    "description": f"{'原始' if is_original else '修改后'}主要诊断" if i == 0 else f"{'原始' if is_original else '修改后'}其他诊断",
                    "node_type": node_type,
                    "attributes": {"is_original": is_original, "is_main": i == 0},
                })

        for code in proc_part.split(","):
            code = code.strip()
            if not code:
                continue
            node_type = "procedure"
            node_id = f"{node_type}_{code}"
            if node_id not in node_ids:
                node_ids.add(node_id)
                nodes.append({
                    "node_id": node_id,
                    "code": code,
                    "description": f"{'原始' if is_original else '修改后'}手术操作",
                    "node_type": node_type,
                    "attributes": {"is_original": is_original},
                })

    parse_and_add_codes(original_codes, True)
    parse_and_add_codes(modified_codes, False)

    return {
        "nodes": nodes,
        "edges": edges,
    }


def main() -> int:
    """CLI 主入口函数。

    Returns:
        退出码（0=成功，1=失败）
    """
    parser = build_parser()
    args = parser.parse_args()

    # 处理 cache 子命令
    if args.command == "cache":
        return handle_cache_command(args, parser)

    # 验证参数
    if not args.batch and (not args.original or not args.modified):
        parser.error("必须提供 --original 和 --modified 参数，或使用 --batch 参数")

    if args.batch and (args.original or args.modified):
        parser.error("不能同时使用单病例查询和批量处理参数")

    try:
        # 加载规则
        rules_path = args.rules if args.rules else None
        engine = load_rules(rules_path)

        if args.batch:
            # 批量处理模式
            result = process_batch_file(
                args.batch,
                engine,
                json_output=args.json,
                verbose=args.verbose,
                quiet=args.quiet,
            )
            if result is None:
                return 1
            if args.json:
                print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            # 单病例查询模式
            result = query_single_case(
                args.original,
                args.modified,
                engine,
                age=args.age,
                gender=args.gender,
                json_output=args.json,
                verbose=args.verbose,
                quiet=args.quiet,
            )
            if result and args.json:
                print(json.dumps(result, ensure_ascii=False, indent=2))

        return 0

    except FileNotFoundError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"错误: {e}", file=sys.stderr)
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1


def handle_cache_command(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """处理 cache 子命令。

    Args:
        args: 解析后的命令行参数
        parser: ArgumentParser 实例

    Returns:
        退出码（0=成功，1=失败）
    """
    cache = get_cache_manager()

    if args.clear:
        count = cache.clear()
        print(f"✅ 缓存已清空（共 {count} 条记录）")
        return 0

    if args.stats:
        stats = cache.get_stats()
        print("📊 缓存统计信息")
        print(f"   命中次数: {stats['hits']}")
        print(f"   未命中次数: {stats['misses']}")
        print(f"   命中率: {stats['hit_rate']:.2%}")
        print(f"   当前缓存大小: {stats['size']} / {stats['max_size']}")
        print(f"   淘汰次数: {stats['evictions']}")
        print(f"   TTL: {stats['ttl_seconds']} 秒")
        return 0

    # 默认显示帮助
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())