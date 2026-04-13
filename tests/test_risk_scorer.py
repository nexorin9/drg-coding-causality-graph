"""风险评分引擎单元测试。"""

import pytest
from unittest.mock import MagicMock

from dr_g_causal.risk_scorer import RiskLevel, RiskScorer, RiskScoreResult
from dr_g_causal.data_loader import MedicalRecord
from dr_g_causal.enumeration_engine import (
    ChangeType,
    ChangeDetectionResult,
    LeverageCode,
    PathDiff,
    GroupingPath,
)
from dr_g_causal.causal_graph_engine import (
    CausalGraphNode,
    CausalGraphEdge,
    NodeType,
    CodeType,
)


class TestRiskLevel:
    """RiskLevel 枚举测试。"""

    def test_from_score_high(self):
        """测试高风险等级判断。"""
        assert RiskLevel.from_score(7.0) == RiskLevel.HIGH
        assert RiskLevel.from_score(8.5) == RiskLevel.HIGH
        assert RiskLevel.from_score(10.0) == RiskLevel.HIGH

    def test_from_score_medium(self):
        """测试中风险等级判断。"""
        assert RiskLevel.from_score(4.0) == RiskLevel.MEDIUM
        assert RiskLevel.from_score(5.5) == RiskLevel.MEDIUM
        assert RiskLevel.from_score(6.9) == RiskLevel.MEDIUM

    def test_from_score_low(self):
        """测试低风险等级判断。"""
        assert RiskLevel.from_score(0.0) == RiskLevel.LOW
        assert RiskLevel.from_score(2.5) == RiskLevel.LOW
        assert RiskLevel.from_score(3.9) == RiskLevel.LOW


class TestRiskScorer:
    """RiskScorer 类测试。"""

    def setup_method(self):
        """设置测试环境。"""
        self.scorer = RiskScorer(seed=42)

        # 创建模拟病案记录
        self.record = MedicalRecord(
            record_id="MR20240001000001",
            main_diagnosis="J18.9",
            other_diagnoses=["I10", "E11.9"],
            procedures=["31.1", "45.1"],
            age=65,
            gender="男",
            admission_dept="呼吸内科",
            drg_code="JR1",
        )

    def _create_mock_path(self, code: str) -> GroupingPath:
        """创建模拟分组路径。"""
        mdc_node = CausalGraphNode(
            node_id=f"MDC_{code[0]}",
            code=code[0],
            code_type=CodeType.DIAGNOSIS,
            description=f"MDC-{code[0]}",
            node_type=NodeType.MDC,
        )
        adrg_node = CausalGraphNode(
            node_id=f"ADRG_{code}",
            code=code,
            code_type=CodeType.DIAGNOSIS,
            description=f"ADRG-{code}",
            node_type=NodeType.ADRG,
        )
        edge = CausalGraphEdge(
            from_node=mdc_node,
            to_node=adrg_node,
            condition="*",
            priority=0,
            description=f"{code[0]} -> {code}",
        )

        path = GroupingPath(
            segments=[],
            final_drg=code,
            is_complete=True,
        )
        return path

    def test_init_with_seed(self):
        """测试使用种子初始化。"""
        scorer = RiskScorer(seed=123)
        assert scorer.seed == 123

    def test_init_without_seed(self):
        """测试不使用种子初始化。"""
        scorer = RiskScorer()
        assert scorer.seed is None

    def test_calculate_no_change(self):
        """测试无变更情况下的评分。"""
        change = ChangeDetectionResult(
            original_path=self._create_mock_path("JR1"),
            modified_path=self._create_mock_path("JR1"),
            path_diff=None,
            leverage_codes=[],
            change_type=ChangeType.NO_CHANGE,
            changed=False,
        )

        result = self.scorer.calculate(self.record, change)

        assert result.score == 0.0
        assert result.level == RiskLevel.LOW
        assert result.explanation == "编码未发生变化，无风险。"

    def test_calculate_with_drg_change(self):
        """测试 DRG 分组变化情况下的评分。"""
        orig_path = self._create_mock_path("JR1")
        mod_path = self._create_mock_path("JR2")

        leverage_codes = [
            LeverageCode(
                code="31.1",
                code_type="procedure",
                change_type="modified",
                impact_score=0.9,
                description="手术操作编码变更",
            )
        ]

        change = ChangeDetectionResult(
            original_path=orig_path,
            modified_path=mod_path,
            path_diff=PathDiff(drg_changed=True, mdc_changed=False),
            leverage_codes=leverage_codes,
            change_type=ChangeType.DRG_CHANGED,
            changed=True,
        )

        result = self.scorer.calculate(self.record, change)

        assert result.score >= 4.0  # 至少应该是中风险
        assert result.level in [RiskLevel.HIGH, RiskLevel.MEDIUM]
        assert result.adverse_drg_change is True

    def test_calculate_with_high_leverage(self):
        """测试高杠杆编码情况下的评分。"""
        orig_path = self._create_mock_path("JR1")
        mod_path = self._create_mock_path("JR1")

        # 添加高影响分数的手术操作编码
        leverage_codes = [
            LeverageCode(
                code="31.1",
                code_type="procedure",
                change_type="added",
                impact_score=1.0,
                description="新增高风险手术操作",
            )
        ]

        change = ChangeDetectionResult(
            original_path=orig_path,
            modified_path=mod_path,
            path_diff=PathDiff(drg_changed=True, mdc_changed=False),
            leverage_codes=leverage_codes,
            change_type=ChangeType.DRG_CHANGED,
            changed=True,
        )

        result = self.scorer.calculate(self.record, change)

        # 高杠杆因子应该推高分数
        assert result.score > 0.0

    def test_calculate_batch(self):
        """测试批量评分。"""
        records = [self.record, self.record]
        changes = [
            ChangeDetectionResult(
                original_path=None,
                modified_path=None,
                path_diff=None,
                leverage_codes=[],
                change_type=ChangeType.NO_CHANGE,
                changed=False,
            ),
            ChangeDetectionResult(
                original_path=self._create_mock_path("JR1"),
                modified_path=self._create_mock_path("JR2"),
                path_diff=PathDiff(drg_changed=True),
                leverage_codes=[],
                change_type=ChangeType.DRG_CHANGED,
                changed=True,
            ),
        ]

        results = self.scorer.calculate_batch(records, changes)

        assert len(results) == 2
        assert results[0].level == RiskLevel.LOW
        assert results[1].score > results[0].score

    def test_calculate_batch_mismatched_length(self):
        """测试批量评分时记录数量不匹配。"""
        records = [self.record]
        changes = [
            ChangeDetectionResult(
                original_path=None,
                modified_path=None,
                path_diff=None,
                leverage_codes=[],
                change_type=ChangeType.NO_CHANGE,
                changed=False,
            ),
            ChangeDetectionResult(
                original_path=None,
                modified_path=None,
                path_diff=None,
                leverage_codes=[],
                change_type=ChangeType.NO_CHANGE,
                changed=False,
            ),
        ]

        with pytest.raises(ValueError, match="记录数量与变更数量不匹配"):
            self.scorer.calculate_batch(records, changes)

    def test_get_leverage_factor(self):
        """测试高杠杆因子计算。"""
        # 无高杠杆编码
        change_empty = ChangeDetectionResult(
            original_path=None,
            modified_path=None,
            path_diff=None,
            leverage_codes=[],
            change_type=ChangeType.NO_CHANGE,
            changed=False,
        )
        assert self.scorer._get_leverage_factor(change_empty) == 0.0

        # 有高杠杆编码
        leverage_codes = [
            LeverageCode(
                code="31.1",
                code_type="procedure",
                change_type="added",
                impact_score=0.9,
                description="手术操作",
            ),
            LeverageCode(
                code="J18.9",
                code_type="diagnosis",
                change_type="removed",
                impact_score=0.7,
                description="诊断",
            ),
        ]

        change_with_leverage = ChangeDetectionResult(
            original_path=None,
            modified_path=None,
            path_diff=None,
            leverage_codes=leverage_codes,
            change_type=ChangeType.PATH_CHANGED,
            changed=True,
        )

        factor = self.scorer._get_leverage_factor(change_with_leverage)
        # 手术操作权重1.5，诊断权重1.0
        # (0.9 * 1.5 + 0.7 * 1.0) / (1.5 + 1.0) = 2.05 / 2.5 = 0.82
        assert 0.8 <= factor <= 0.85

    def test_is_adverse_drg_change(self):
        """测试不利 DRG 变化判断。"""
        # MDC 变化
        change_mdc = ChangeDetectionResult(
            original_path=None,
            modified_path=None,
            path_diff=PathDiff(drg_changed=True, mdc_changed=True),
            leverage_codes=[],
            change_type=ChangeType.DRG_CHANGED,
            changed=True,
        )
        assert self.scorer._is_adverse_drg_change(change_mdc) is True

        # DRG 变化但 MDC 未变化
        change_no_mdc = ChangeDetectionResult(
            original_path=None,
            modified_path=None,
            path_diff=PathDiff(drg_changed=True, mdc_changed=False),
            leverage_codes=[],
            change_type=ChangeType.DRG_CHANGED,
            changed=True,
        )
        assert self.scorer._is_adverse_drg_change(change_no_mdc) is True

        # 无变化
        change_no = ChangeDetectionResult(
            original_path=None,
            modified_path=None,
            path_diff=None,
            leverage_codes=[],
            change_type=ChangeType.NO_CHANGE,
            changed=False,
        )
        assert self.scorer._is_adverse_drg_change(change_no) is False

    def test_get_risk_distribution(self):
        """测试风险分布统计。"""
        results = [
            RiskScoreResult(score=1.0, level=RiskLevel.LOW),
            RiskScoreResult(score=3.0, level=RiskLevel.LOW),
            RiskScoreResult(score=5.0, level=RiskLevel.MEDIUM),
            RiskScoreResult(score=8.0, level=RiskLevel.HIGH),
        ]

        dist = self.scorer.get_risk_distribution(results)

        assert dist["low"] == 2
        assert dist["medium"] == 1
        assert dist["high"] == 1

    def test_get_average_score(self):
        """测试平均分数计算。"""
        results = [
            RiskScoreResult(score=2.0, level=RiskLevel.LOW),
            RiskScoreResult(score=4.0, level=RiskLevel.MEDIUM),
            RiskScoreResult(score=6.0, level=RiskLevel.MEDIUM),
        ]

        avg = self.scorer.get_average_score(results)
        assert avg == 4.0

    def test_get_average_score_empty(self):
        """测试空结果列表的平均分数。"""
        avg = self.scorer.get_average_score([])
        assert avg == 0.0

    def test_risk_score_result_to_dict(self):
        """测试结果转换为字典。"""
        result = RiskScoreResult(
            score=7.5,
            level=RiskLevel.HIGH,
            leverage_codes=[
                LeverageCode(
                    code="31.1",
                    code_type="procedure",
                    change_type="added",
                    impact_score=0.9,
                    description="新增手术",
                )
            ],
            historical_prob=0.75,
            explanation="测试解释",
            record_id="MR001",
            change_type="drg_changed",
            adverse_drg_change=True,
        )

        d = result.to_dict()

        assert d["score"] == 7.5
        assert d["level"] == "high"
        assert d["historical_prob"] == 0.75
        assert d["record_id"] == "MR001"
        assert len(d["leverage_codes"]) == 1


class TestRiskScorerEdgeCases:
    """RiskScorer 边界情况测试。"""

    def setup_method(self):
        """设置测试环境。"""
        self.scorer = RiskScorer(seed=42)

        self.record = MedicalRecord(
            record_id="MR20240001000001",
            main_diagnosis="J18.9",
            other_diagnoses=[],
            procedures=[],
            age=65,
            gender="男",
            admission_dept="呼吸内科",
            drg_code="JR1",
        )

    def _create_mock_path(self, code: str) -> GroupingPath:
        """创建模拟分组路径。"""
        mdc_node = CausalGraphNode(
            node_id=f"MDC_{code[0]}",
            code=code[0],
            code_type=CodeType.DIAGNOSIS,
            description=f"MDC-{code[0]}",
            node_type=NodeType.MDC,
        )
        adrg_node = CausalGraphNode(
            node_id=f"ADRG_{code}",
            code=code,
            code_type=CodeType.DIAGNOSIS,
            description=f"ADRG-{code}",
            node_type=NodeType.ADRG,
        )
        edge = CausalGraphEdge(
            from_node=mdc_node,
            to_node=adrg_node,
            condition="*",
            priority=0,
        )

        path = GroupingPath(
            segments=[],
            final_drg=code,
            is_complete=True,
        )
        return path

    def test_calculate_with_empty_leverage_codes(self):
        """测试只有路径变化但无高杠杆编码的情况。"""
        orig_path = self._create_mock_path("JR1")
        mod_path = self._create_mock_path("JR2")

        change = ChangeDetectionResult(
            original_path=orig_path,
            modified_path=mod_path,
            path_diff=PathDiff(drg_changed=True),
            leverage_codes=[],  # 无高杠杆编码
            change_type=ChangeType.DRG_CHANGED,
            changed=True,
        )

        result = self.scorer.calculate(self.record, change)

        # 应该有分数但主要来自历史概率
        assert result.score > 0.0
        assert len(result.explanation) > 0

    def test_calculate_with_none_paths(self):
        """测试路径为空的情况。"""
        change = ChangeDetectionResult(
            original_path=None,
            modified_path=None,
            path_diff=None,
            leverage_codes=[],
            change_type=ChangeType.PATH_CHANGED,
            changed=True,
        )

        result = self.scorer.calculate(self.record, change)

        # 应该能处理 None 路径
        assert result.score > 0.0

    def test_score_bounds(self):
        """测试分数边界。"""
        # 测试分数不会超出 0-10 范围
        leverage_codes = [
            LeverageCode(
                code="31.1",
                code_type="procedure",
                change_type="added",
                impact_score=1.0,
                description="手术",
            )
        ]

        change = ChangeDetectionResult(
            original_path=self._create_mock_path("JR1"),
            modified_path=self._create_mock_path("JR2"),
            path_diff=PathDiff(drg_changed=True),
            leverage_codes=leverage_codes,
            change_type=ChangeType.DRG_CHANGED,
            changed=True,
        )

        result = self.scorer.calculate(self.record, change)

        assert 0.0 <= result.score <= 10.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
