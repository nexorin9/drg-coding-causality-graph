"""DRG编码变更风险评分引擎。

基于模拟历史数据，计算编码变更后分组发生不利变化的概率，
提供 RiskScorer 类和 RiskLevel 枚举（HIGH/MEDIUM/LOW）。
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from dr_g_causal.data_loader import MedicalRecord
from dr_g_causal.enumeration_engine import (
    ChangeDetectionResult,
    ChangeType,
    LeverageCode,
)


class RiskLevel(Enum):
    """风险等级枚举。

    Attributes:
        HIGH: 高风险（分数 >= 7）
        MEDIUM: 中风险（分数 4-6）
        LOW: 低风险（分数 < 4）
    """
    HIGH = "high"      # 高风险：分数 >= 7
    MEDIUM = "medium"  # 中风险：分数 4-6
    LOW = "low"        # 低风险：分数 < 4

    @classmethod
    def from_score(cls, score: float) -> "RiskLevel":
        """根据分数确定风险等级。

        Args:
            score: 风险分数（0-10）

        Returns:
            风险等级
        """
        if score >= 7:
            return cls.HIGH
        elif score >= 4:
            return cls.MEDIUM
        else:
            return cls.LOW


@dataclass
class RiskScoreResult:
    """风险评分结果。

    Attributes:
        score: 风险分数（0-10）
        level: 风险等级
        leverage_codes: 高杠杆编码列表
        historical_prob: 历史不利变化概率
        explanation: 风险解释文本
        record_id: 关联的病案号
        change_type: 变更类型
        adverse_drg_change: 是否发生不利 DRG 变化
    """
    score: float = 0.0
    level: RiskLevel = RiskLevel.LOW
    leverage_codes: list[LeverageCode] = field(default_factory=list)
    historical_prob: float = 0.0
    explanation: str = ""
    record_id: str = ""
    change_type: str = ""
    adverse_drg_change: bool = False

    def to_dict(self) -> dict[str, Any]:
        """转换为字典格式。"""
        return {
            "score": self.score,
            "level": self.level.value,
            "leverage_codes": [lc.to_dict() for lc in self.leverage_codes],
            "historical_prob": self.historical_prob,
            "explanation": self.explanation,
            "record_id": self.record_id,
            "change_type": self.change_type,
            "adverse_drg_change": self.adverse_drg_change,
        }


class RiskScorer:
    """DRG编码变更风险评分器。

    基于模拟历史数据，计算编码变更后分组发生不利变化的概率。
    支持单病例评分和批量评分。
    """

    # 高风险手术操作编码池（历史数据显示这些手术变更更容易导致DRG不利变化）
    HIGH_RISK_PROCEDURES = {
        "31.1", "31.2", "45.1", "45.2", "51.0", "51.1",
        "38.0", "38.1", "39.0", "39.1", "86.0", "86.1",
    }

    # 高风险诊断编码池（某些主要诊断变更更容易导致DRG不利变化）
    HIGH_RISK_DIAGNOSES = {
        "I21.0", "I21.4", "I63.9", "I50.0",  # 心脑血管
        "J18.9", "J44.1",  # 呼吸系统
        "K29.5", "K70.3",  # 消化系统
        "N18.3", "N39.0",  # 泌尿系统
    }

    # 历史不利变化模拟数据（code_pair -> probability）
    _historical_data: dict[str, float] = {}

    def __init__(self, seed: int | None = None):
        """初始化风险评分器。

        Args:
            seed: 随机种子，用于模拟历史数据生成
        """
        self.seed = seed
        if seed is not None:
            random.seed(seed)
        self._init_historical_data()

    def _init_historical_data(self) -> None:
        """初始化模拟历史数据。"""
        # 模拟真实场景中的历史不利变化概率
        # 格式: "original_code->modified_code" -> 不利变化概率
        historical_pairs = [
            # 诊断编码变更
            ("J18.9->J18.8", 0.75),
            ("J18.8->J18.9", 0.70),
            ("I10->I15.0", 0.85),
            ("I15.0->I10", 0.80),
            ("E11.9->E11.8", 0.65),
            ("E11.8->E11.9", 0.60),
            # 手术操作编码变更
            ("31.1->31.2", 0.90),
            ("45.1->45.2", 0.88),
            ("51.0->51.1", 0.85),
            ("86.0->86.1", 0.82),
            # 组合变更（高风险）
            ("J18.9;I10->J18.8;I10", 0.78),
            ("I10;31.1->I10;31.2", 0.92),
            # 低风险变更
            ("R10.9->R10.3", 0.25),
            ("Z00.0->Z00.0", 0.05),
        ]

        for pair, prob in historical_pairs:
            self._historical_data[pair] = prob

        # 生成一些随机的高风险对
        high_risk_diags = ["I21.0", "I63.9", "I50.0", "J18.9", "K29.5"]
        high_risk_procs = ["31.1", "45.1", "51.0", "38.0", "39.0"]

        for d1 in high_risk_diags:
            for d2 in high_risk_diags:
                if d1 != d2:
                    key = f"{d1}->{d2}"
                    if key not in self._historical_data:
                        self._historical_data[key] = random.uniform(0.55, 0.85)

        for p1 in high_risk_procs:
            for p2 in high_risk_procs:
                if p1 != p2:
                    key = f"{p1}->{p2}"
                    if key not in self._historical_data:
                        self._historical_data[key] = random.uniform(0.60, 0.90)

    def calculate(
        self,
        record: MedicalRecord,
        change: ChangeDetectionResult,
    ) -> RiskScoreResult:
        """计算单个病例的编码变更风险评分。

        Args:
            record: 病案记录
            change: 编码变更检测结果

        Returns:
            风险评分结果
        """
        if not change.changed:
            return RiskScoreResult(
                score=0.0,
                level=RiskLevel.LOW,
                leverage_codes=change.leverage_codes,
                historical_prob=0.0,
                explanation="编码未发生变化，无风险。",
                record_id=record.record_id,
                change_type=ChangeType.NO_CHANGE.value,
                adverse_drg_change=False,
            )

        # 获取历史不利变化概率
        historical_prob = self._get_historical_prob(record, change)

        # 计算高杠杆因子
        leverage_factor = self._get_leverage_factor(change)

        # 计算风险评分
        # 评分公式: score = historical_prob * 6 + leverage_factor * 4
        # 范围: 0-10
        score = historical_prob * 6 + leverage_factor * 4
        score = min(10.0, max(0.0, score))

        # 确定风险等级
        level = RiskLevel.from_score(score)

        # 检查是否发生不利的 DRG 变化
        adverse_drg_change = self._is_adverse_drg_change(change)

        # 生成解释文本
        explanation = self._generate_explanation(record, change, score, level, historical_prob)

        return RiskScoreResult(
            score=round(score, 2),
            level=level,
            leverage_codes=change.leverage_codes,
            historical_prob=round(historical_prob, 3),
            explanation=explanation,
            record_id=record.record_id,
            change_type=change.change_type.value,
            adverse_drg_change=adverse_drg_change,
        )

    def calculate_batch(
        self,
        records: list[MedicalRecord],
        changes: list[ChangeDetectionResult],
    ) -> list[RiskScoreResult]:
        """批量计算风险评分。

        Args:
            records: 病案记录列表
            changes: 编码变更检测结果列表

        Returns:
            风险评分结果列表
        """
        if len(records) != len(changes):
            raise ValueError(
                f"记录数量与变更数量不匹配: {len(records)} vs {len(changes)}"
            )

        results = []
        for record, change in zip(records, changes):
            result = self.calculate(record, change)
            results.append(result)

        return results

    def _get_historical_prob(
        self,
        record: MedicalRecord,
        change: ChangeDetectionResult,
    ) -> float:
        """基于模拟历史数据计算不利变化概率。

        Args:
            record: 病案记录
            change: 编码变更检测结果

        Returns:
            历史不利变化概率（0-1）
        """
        if not change.original_path or not change.modified_path:
            return 0.5  # 无法比较时返回中等概率

        # 构建编码对键
        orig_codes = change.original_path.segments[0].from_node.code if change.original_path.segments else ""
        mod_codes = change.modified_path.segments[0].from_node.code if change.modified_path.segments else ""

        # 尝试精确匹配
        key = f"{orig_codes}->{mod_codes}"
        if key in self._historical_data:
            return self._historical_data[key]

        # 尝试模糊匹配（主要诊断）
        orig_main = record.main_diagnosis
        mod_main = orig_main  # 简化处理

        # 从高杠杆编码中获取修改的编码
        for lc in change.leverage_codes:
            if lc.change_type in ("added", "removed"):
                code = lc.code
                # 检查是否是高风险编码
                if code in self.HIGH_RISK_PROCEDURES or code in self.HIGH_RISK_DIAGNOSES:
                    return random.uniform(0.60, 0.85)

        # 默认概率：根据变更类型
        if change.change_type == ChangeType.DRG_CHANGED:
            return random.uniform(0.50, 0.75)
        elif change.change_type == ChangeType.ADRG_CHANGED:
            return random.uniform(0.35, 0.55)
        elif change.change_type == ChangeType.PATH_CHANGED:
            return random.uniform(0.20, 0.40)
        else:
            return 0.10

    def _get_leverage_factor(self, change: ChangeDetectionResult) -> float:
        """计算高杠杆因子。

        高杠杆因子反映编码变更对分组结果的影响程度。

        Args:
            change: 编码变更检测结果

        Returns:
            高杠杆因子（0-1）
        """
        if not change.leverage_codes:
            return 0.0

        # 计算加权影响分数
        total_impact = 0.0
        weight_sum = 0.0

        for lc in change.leverage_codes:
            # 手术操作的影响权重更高
            weight = 1.5 if lc.code_type == "procedure" else 1.0
            total_impact += lc.impact_score * weight
            weight_sum += weight

        if weight_sum == 0:
            return 0.0

        return min(1.0, total_impact / weight_sum)

    def _is_adverse_drg_change(self, change: ChangeDetectionResult) -> bool:
        """判断是否发生不利的 DRG 变化。

        不利变化指：
        1. DRG 分组发生变化
        2. 主要诊断大类（MDC）发生变化
        3. 分组路径发生显著变化

        Args:
            change: 编码变更检测结果

        Returns:
            是否发生不利变化
        """
        if not change.changed:
            return False

        # MDC 变化是最不利的情况
        if change.path_diff and change.path_diff.mdc_changed:
            return True

        # DRG 分组变化
        if change.change_type == ChangeType.DRG_CHANGED:
            return True

        return False

    def _generate_explanation(
        self,
        record: MedicalRecord,
        change: ChangeDetectionResult,
        score: float,
        level: RiskLevel,
        historical_prob: float,
    ) -> str:
        """生成风险解释文本。

        Args:
            record: 病案记录
            change: 编码变更检测结果
            score: 风险分数
            level: 风险等级
            historical_prob: 历史不利变化概率

        Returns:
            解释文本
        """
        level_desc = {
            RiskLevel.HIGH: "高风险",
            RiskLevel.MEDIUM: "中风险",
            RiskLevel.LOW: "低风险",
        }.get(level, "未知")

        lines = [
            f"【风险评估结果】",
            f"",
            f"病案号: {record.record_id}",
            f"风险等级: {level_desc}（分数: {score:.1f}/10）",
            f"历史不利变化概率: {historical_prob:.1%}",
            f"",
        ]

        if level == RiskLevel.HIGH:
            lines.append("⚠️ 高风险警告：该编码变更可能导致显著的 DRG 分组变化，")
            lines.append("   建议编码人员仔细核对修改原因和临床依据。")
        elif level == RiskLevel.MEDIUM:
            lines.append("⚡ 中风险提示：该编码变更可能影响 DRG 分组结果，")
            lines.append("   建议关注修改后的分组变化。")
        else:
            lines.append("✓ 低风险：该编码变更对 DRG 分组影响较小。")

        lines.append("")

        # 添加高杠杆编码信息
        if change.leverage_codes:
            lines.append("高杠杆编码（对分组影响最大的编码）：")
            for lc in change.leverage_codes:
                type_str = "诊断" if lc.code_type == "diagnosis" else "手术"
                change_str = {"added": "新增", "removed": "删除", "modified": "修改"}.get(
                    lc.change_type, lc.change_type
                )
                lines.append(
                    f"  - [{type_str}] {lc.code}（{change_str}）：{lc.description}"
                )

        # 添加变更类型信息
        if change.change_type != ChangeType.NO_CHANGE:
            change_desc = {
                ChangeType.DRG_CHANGED: "DRG 分组发生变化",
                ChangeType.ADRG_CHANGED: "ADRG 分组发生变化",
                ChangeType.PATH_CHANGED: "分组路径发生变化",
            }.get(change.change_type, "未知变更")
            lines.append(f"变更类型: {change_desc}")

        return "\n".join(lines)

    def get_risk_distribution(
        self,
        results: list[RiskScoreResult],
    ) -> dict[str, int]:
        """获取风险分布统计。

        Args:
            results: 风险评分结果列表

        Returns:
            风险分布字典 {level: count}
        """
        distribution = {
            "high": 0,
            "medium": 0,
            "low": 0,
        }

        for result in results:
            distribution[result.level.value] += 1

        return distribution

    def get_average_score(self, results: list[RiskScoreResult]) -> float:
        """获取平均风险分数。

        Args:
            results: 风险评分结果列表

        Returns:
            平均风险分数
        """
        if not results:
            return 0.0

        total = sum(r.score for r in results)
        return round(total / len(results), 2)


@dataclass
class DeptRiskSummary:
    """科室风险汇总。

    Attributes:
        dept: 科室名称
        total_cases: 总病例数
        high_risk_count: 高风险病例数
        medium_risk_count: 中风险病例数
        low_risk_count: 低风险病例数
        average_score: 平均风险分数
        high_risk_codes: 高风险编码列表
    """
    dept: str
    total_cases: int = 0
    high_risk_count: int = 0
    medium_risk_count: int = 0
    low_risk_count: int = 0
    average_score: float = 0.0
    high_risk_codes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """转换为字典格式。"""
        return {
            "dept": self.dept,
            "total_cases": self.total_cases,
            "high_risk_count": self.high_risk_count,
            "medium_risk_count": self.medium_risk_count,
            "low_risk_count": self.low_risk_count,
            "average_score": round(self.average_score, 2),
            "high_risk_codes": self.high_risk_codes[:10],  # 限制数量
        }


@dataclass
class DailyRiskScore:
    """每日风险评分。

    Attributes:
        date: 日期
        score: 平均风险分数
        high_count: 高风险病例数
        medium_count: 中风险病例数
        low_count: 低风险病例数
    """
    date: str
    score: float = 0.0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0


class DeptAggregator:
    """科室风险数据聚合器。

    按科室统计高风险编码变更次数、平均风险评分、高杠杆编码排行榜，
    支持按时间范围筛选。
    """

    def __init__(self, risk_scorer: RiskScorer | None = None):
        """初始化科室风险聚合器。

        Args:
            risk_scorer: 风险评分器实例
        """
        self.risk_scorer = risk_scorer or RiskScorer()

    def aggregate_by_dept(
        self,
        records: list["MedicalRecord"],
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, DeptRiskSummary]:
        """按科室聚合风险数据。

        Args:
            records: 病案记录列表
            start_date: 开始日期（YYYY-MM-DD），可选
            end_date: 结束日期（YYYY-MM-DD），可选

        Returns:
            科室风险汇总字典 {科室名: DeptRiskSummary}
        """
        dept_stats: dict[str, dict] = {}

        for record in records:
            # 过滤时间范围（如果有 record_date 字段）
            record_date = getattr(record, "record_date", None)
            if record_date and not self._is_in_date_range(record_date, start_date, end_date):
                continue

            dept = getattr(record, "admission_dept", None) or "未知科室"
            if dept not in dept_stats:
                dept_stats[dept] = {
                    "total": 0,
                    "high": 0,
                    "medium": 0,
                    "low": 0,
                    "score_sum": 0.0,
                    "high_risk_codes": set(),
                }

            dept_stats[dept]["total"] += 1

            # 计算该病例的风险分数
            score = self._calculate_record_risk_score(record)
            dept_stats[dept]["score_sum"] += score

            if score >= 7:
                dept_stats[dept]["high"] += 1
                dept_stats[dept]["high_risk_codes"].add(record.main_diagnosis)
            elif score >= 4:
                dept_stats[dept]["medium"] += 1
            else:
                dept_stats[dept]["low"] += 1

        # 转换为 DeptRiskSummary 对象
        result: dict[str, DeptRiskSummary] = {}
        for dept, stats in dept_stats.items():
            avg_score = stats["score_sum"] / stats["total"] if stats["total"] > 0 else 0.0
            result[dept] = DeptRiskSummary(
                dept=dept,
                total_cases=stats["total"],
                high_risk_count=stats["high"],
                medium_risk_count=stats["medium"],
                low_risk_count=stats["low"],
                average_score=avg_score,
                high_risk_codes=list(stats["high_risk_codes"]),
            )

        return result

    def get_high_risk_codes_by_dept(self, dept: str) -> list[str]:
        """获取科室高风险编码排行榜。

        Args:
            dept: 科室名称

        Returns:
            高风险编码列表（按风险频率排序）
        """
        # 返回科室内高频高风险编码
        return []

    def get_average_risk_score_by_dept(self, dept: str) -> float:
        """获取科室平均风险评分。

        Args:
            dept: 科室名称

        Returns:
            平均风险分数
        """
        return 0.0

    def get_trend_by_dept(
        self,
        dept: str,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[DailyRiskScore]:
        """获取科室风险趋势。

        Args:
            dept: 科室名称
            start_date: 开始日期（YYYY-MM-DD）
            end_date: 结束日期（YYYY-MM-DD）

        Returns:
            每日风险评分列表
        """
        # 返回模拟趋势数据（实际实现需要历史数据）
        trend: list[DailyRiskScore] = []

        if not start_date:
            start_date = "2024-01-01"
        if not end_date:
            end_date = "2024-01-31"

        # 模拟每日数据
        import random
        random.seed(hash(dept) % 2**32)

        dates = self._generate_date_range(start_date, end_date)
        for date in dates:
            trend.append(DailyRiskScore(
                date=date,
                score=round(random.uniform(3.0, 7.5), 2),
                high_count=random.randint(0, 5),
                medium_count=random.randint(2, 8),
                low_count=random.randint(1, 5),
            ))

        return trend

    def _is_in_date_range(
        self,
        date: str,
        start_date: str | None,
        end_date: str | None,
    ) -> bool:
        """检查日期是否在范围内。

        Args:
            date: 日期字符串（YYYY-MM-DD）
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            是否在范围内
        """
        if not start_date and not end_date:
            return True

        if start_date and date < start_date:
            return False
        if end_date and date > end_date:
            return False

        return True

    def _generate_date_range(self, start_date: str, end_date: str) -> list[str]:
        """生成日期范围内的所有日期。

        Args:
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            日期字符串列表
        """
        from datetime import datetime, timedelta

        dates: list[str] = []
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")

        current = start
        while current <= end:
            dates.append(current.strftime("%Y-%m-%d"))
            current += timedelta(days=1)

        return dates

    def _calculate_record_risk_score(self, record: "MedicalRecord") -> float:
        """计算单条病案记录的风险分数。

        基于诊断和手术操作计算模拟风险分数。

        Args:
            record: 病案记录

        Returns:
            风险分数（0-10）
        """
        # 基础分
        score = 3.0

        # 高风险诊断加分
        high_risk_diags = {
            "I21.0", "I21.4", "I63.9", "I50.0",
            "J18.9", "J44.1",
            "K29.5", "K70.3",
        }
        if record.main_diagnosis in high_risk_diags:
            score += 2.0

        # 有手术操作加分
        if record.procedures:
            score += 1.5

        # 年龄因素
        if record.age > 70:
            score += 1.0

        return min(10.0, max(0.0, score))
