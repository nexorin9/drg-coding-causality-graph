"""分组路径枚举探测引擎单元测试。"""

import pytest

from dr_g_causal.enumeration_engine import (
    EnumerationEngine,
    ExplanationGenerator,
    ChangeType,
    RiskLevel,
    CodePair,
    LeverageCode,
    PathDiff,
    ChangeDetectionResult,
)
from dr_g_causal.causal_graph_engine import CausalGraphEngine


# 测试数据（与 test_causal_graph_engine.py 保持一致）
SAMPLE_RULES = {
    "version": "1.0",
    "description": "测试规则",
    "rules": [
        {
            "mdc_code": "E",
            "mdc_name": "呼吸系统疾病",
            "adrg_code": "EJ1",
            "adrg_name": "呼吸系统手术",
            "adrg_to_drg_condition": "has_procedure:31.1",
            "drg_code": "EJ11",
            "drg_name": "呼吸系统手术伴并发症",
            "mdc_to_adrg_condition": "has_diagnosis:J*",
            "mdc_to_adrg_priority": 1,
        },
        {
            "mdc_code": "E",
            "mdc_name": "呼吸系统疾病",
            "adrg_code": "EJ1",
            "adrg_name": "呼吸系统手术",
            "adrg_to_drg_condition": "not_has_procedure:31.1",
            "drg_code": "EJ12",
            "drg_name": "呼吸系统手术不伴并发症",
            "mdc_to_adrg_condition": "has_diagnosis:J*",
            "mdc_to_adrg_priority": 1,
        },
        {
            "mdc_code": "E",
            "mdc_name": "呼吸系统疾病",
            "adrg_code": "EJ2",
            "adrg_name": "呼吸系统诊断",
            "adrg_to_drg_condition": "*",
            "drg_code": "EJ21",
            "drg_name": "呼吸系统诊断",
            "mdc_to_adrg_condition": "has_diagnosis:J*",
            "mdc_to_adrg_priority": 2,
        },
        {
            "mdc_code": "F",
            "mdc_name": "循环系统疾病",
            "adrg_code": "FJ1",
            "adrg_name": "心血管手术",
            "adrg_to_drg_condition": "has_procedure:36.1",
            "drg_code": "FJ11",
            "drg_name": "心血管手术伴支架",
            "mdc_to_adrg_condition": "has_diagnosis:I*",
            "mdc_to_adrg_priority": 1,
        },
        {
            "mdc_code": "F",
            "mdc_name": "循环系统疾病",
            "adrg_code": "FJ1",
            "adrg_name": "心血管手术",
            "adrg_to_drg_condition": "has_procedure:36.0",
            "drg_code": "FJ12",
            "drg_name": "心血管手术伴造影",
            "mdc_to_adrg_condition": "has_diagnosis:I*",
            "mdc_to_adrg_priority": 1,
        },
    ],
}


@pytest.fixture
def causal_engine():
    """创建因果图谱引擎（fixture）。"""
    engine = CausalGraphEngine()
    engine.load_rules_from_dict(SAMPLE_RULES)
    return engine


@pytest.fixture
def enumeration_engine(causal_engine):
    """创建枚举引擎（fixture）。"""
    return EnumerationEngine(causal_engine)


@pytest.fixture
def explanation_generator(causal_engine):
    """创建解释生成器（fixture）。"""
    return ExplanationGenerator(causal_engine)


class TestCodePair:
    """测试编码对数据类。"""

    def test_code_pair_creation(self):
        """测试编码对创建。"""
        pair = CodePair(
            original_codes="J18.9;I10",
            modified_codes="J18.8;I10",
            change_type=ChangeType.DRG_CHANGED,
        )
        assert pair.original_codes == "J18.9;I10"
        assert pair.modified_codes == "J18.8;I10"
        assert pair.change_type == ChangeType.DRG_CHANGED

    def test_code_pair_to_dict(self):
        """测试编码对转换为字典。"""
        pair = CodePair(
            original_codes="J18.9",
            modified_codes="J18.8",
            change_type=ChangeType.NO_CHANGE,
        )
        d = pair.to_dict()
        assert d["original_codes"] == "J18.9"
        assert d["modified_codes"] == "J18.8"
        assert d["change_type"] == "no_change"


class TestLeverageCode:
    """测试高杠杆编码数据类。"""

    def test_leverage_code_creation(self):
        """测试高杠杆编码创建。"""
        lc = LeverageCode(
            code="31.1",
            code_type="procedure",
            change_type="added",
            impact_score=0.9,
            description="新增手术操作",
        )
        assert lc.code == "31.1"
        assert lc.code_type == "procedure"
        assert lc.change_type == "added"
        assert lc.impact_score == 0.9

    def test_leverage_code_to_dict(self):
        """测试高杠杆编码转换为字典。"""
        lc = LeverageCode(
            code="J18.9",
            code_type="diagnosis",
            change_type="removed",
            impact_score=0.8,
            description="删除诊断编码",
        )
        d = lc.to_dict()
        assert d["code"] == "J18.9"
        assert d["code_type"] == "diagnosis"
        assert d["change_type"] == "removed"
        assert d["impact_score"] == 0.8


class TestPathDiff:
    """测试路径差异数据类。"""

    def test_path_diff_creation(self):
        """测试路径差异创建。"""
        diff = PathDiff(
            drg_changed=True,
            mdc_changed=False,
            adrg_changed=False,
            condition_changes=[{"segment": "test", "original": "*", "modified": "has_diagnosis:J*"}],
        )
        assert diff.drg_changed is True
        assert diff.mdc_changed is False
        assert diff.adrg_changed is False
        assert len(diff.condition_changes) == 1

    def test_path_diff_defaults(self):
        """测试路径差异默认值。"""
        diff = PathDiff()
        assert diff.drg_changed is False
        assert diff.mdc_changed is False
        assert diff.adrg_changed is False
        assert diff.condition_changes == []

    def test_path_diff_to_dict(self):
        """测试路径差异转换为字典。"""
        diff = PathDiff(drg_changed=True)
        d = diff.to_dict()
        assert d["drg_changed"] is True
        assert d["mdc_changed"] is False


class TestEnumerationEngine:
    """测试分组路径枚举探测引擎。"""

    def test_engine_initialization(self, enumeration_engine):
        """测试引擎初始化。"""
        assert enumeration_engine.causal_engine is not None

    def test_parse_codes_with_procedures(self, enumeration_engine):
        """测试解析带手术操作的编码字符串。"""
        diag, proc = enumeration_engine._parse_codes("J18.9,I10;31.1,45.1")
        assert diag == ["J18.9", "I10"]
        assert proc == ["31.1", "45.1"]

    def test_parse_codes_without_procedures(self, enumeration_engine):
        """测试解析无手术操作的编码字符串。"""
        diag, proc = enumeration_engine._parse_codes("J18.9,I10")
        assert diag == ["J18.9", "I10"]
        assert proc == []

    def test_parse_codes_only_procedures(self, enumeration_engine):
        """测试解析仅有手术操作的编码字符串。"""
        diag, proc = enumeration_engine._parse_codes(";31.1")
        assert diag == []
        assert proc == ["31.1"]

    def test_parse_codes_empty(self, enumeration_engine):
        """测试解析空编码字符串。"""
        diag, proc = enumeration_engine._parse_codes("")
        assert diag == []
        assert proc == []

        diag, proc = enumeration_engine._parse_codes("   ")
        assert diag == []
        assert proc == []

    def test_parse_codes_with_spaces(self, enumeration_engine):
        """测试解析带空格的编码字符串。"""
        diag, proc = enumeration_engine._parse_codes(" J18.9 , I10 ; 31.1 , 45.1 ")
        assert diag == ["J18.9", "I10"]
        assert proc == ["31.1", "45.1"]

    def test_enumerate_paths(self, enumeration_engine):
        """测试枚举分组路径。"""
        paths = enumeration_engine.enumerate_paths(
            diagnosis_codes=["J18.9"],
            procedure_codes=["31.1"],
        )
        assert len(paths) > 0
        assert paths[0].final_drg == "EJ11"

    def test_enumerate_paths_no_procedure(self, enumeration_engine):
        """测试枚举无手术操作的分组路径。"""
        paths = enumeration_engine.enumerate_paths(
            diagnosis_codes=["J18.9"],
            procedure_codes=[],
        )
        assert len(paths) > 0

    def test_compare_paths_both_none(self, enumeration_engine):
        """测试比较两条空路径。"""
        diff = enumeration_engine.compare_paths([], [])
        assert diff is None

    def test_compare_paths_first_none(self, enumeration_engine, causal_engine):
        """测试比较第一条路径为空。"""
        paths2 = causal_engine.find_grouping_path(["J18.9"], ["31.1"])
        diff = enumeration_engine.compare_paths([], paths2)
        # 有一条路径时应该返回 PathDiff，drg_changed 为 True（因为另一条为空）
        assert diff is not None

    def test_compare_paths_same(self, enumeration_engine, causal_engine):
        """测试比较两条相同的路径。"""
        paths1 = causal_engine.find_grouping_path(["J18.9"], ["31.1"])
        paths2 = causal_engine.find_grouping_path(["J18.9"], ["31.1"])
        diff = enumeration_engine.compare_paths(paths1, paths2)
        assert diff is not None
        assert diff.drg_changed is False

    def test_compare_paths_different(self, enumeration_engine, causal_engine):
        """测试比较两条不同的路径。"""
        paths1 = causal_engine.find_grouping_path(["J18.9"], ["31.1"])
        paths2 = causal_engine.find_grouping_path(["J18.9"], [])
        diff = enumeration_engine.compare_paths(paths1, paths2)
        assert diff is not None
        # EJ11 vs EJ12，DRG 发生了变化
        assert diff.drg_changed is True

    def test_detect_change_no_change(self, enumeration_engine):
        """测试检测无变更的情况。"""
        result = enumeration_engine.detect_change(
            original_codes="J18.9;31.1",
            modified_codes="J18.9;31.1",
        )
        assert result.changed is False
        assert result.change_type == ChangeType.NO_CHANGE

    def test_detect_change_drg_changed(self, enumeration_engine):
        """测试检测 DRG 变更的情况。"""
        result = enumeration_engine.detect_change(
            original_codes="J18.9;31.1",
            modified_codes="J18.9;",
        )
        assert result.changed is True
        assert result.change_type == ChangeType.DRG_CHANGED
        # EJ11 -> EJ12

    def test_detect_change_procedure_added(self, enumeration_engine):
        """测试检测新增手术操作导致的变化。"""
        result = enumeration_engine.detect_change(
            original_codes="J18.9",
            modified_codes="J18.9;31.1",
        )
        assert result.changed is True
        assert len(result.leverage_codes) > 0
        # 应该有新增的手术操作编码
        proc_added = [lc for lc in result.leverage_codes if lc.change_type == "added"]
        assert len(proc_added) > 0

    def test_detect_change_diagnosis_added(self, enumeration_engine):
        """测试检测新增诊断导致的变化。

        注意：添加 I10 到 J18.9 不会改变 DRG（两个都是诊断，
        主要诊断仍是 J18.9，分组路径不变）。这是正确的行为。
        """
        result = enumeration_engine.detect_change(
            original_codes="J18.9",
            modified_codes="J18.9,I10",
        )
        # I10 作为额外诊断，不影响 DRG 分组（EJ12）
        assert result.change_type == ChangeType.NO_CHANGE
        assert len(result.leverage_codes) == 1  # 新增 I10
        diag_added = [lc for lc in result.leverage_codes if lc.change_type == "added"]
        assert len(diag_added) == 1
        assert diag_added[0].code == "I10"

    def test_identify_leverage_codes(self, enumeration_engine):
        """测试识别高杠杆编码。"""
        leverage = enumeration_engine._identify_leverage_codes(
            orig_diag=["J18.9"],
            orig_proc=["31.1"],
            mod_diag=["J18.9", "I10"],
            mod_proc=["31.1", "45.1"],
            orig_path=None,
            mod_path=None,
        )
        assert len(leverage) == 2  # 新增 I10 和 45.1
        codes = [lc.code for lc in leverage]
        assert "I10" in codes
        assert "45.1" in codes

    def test_identify_leverage_codes_removal(self, enumeration_engine):
        """测试识别被删除的高杠杆编码。"""
        leverage = enumeration_engine._identify_leverage_codes(
            orig_diag=["J18.9", "I10"],
            orig_proc=["31.1"],
            mod_diag=["J18.9"],
            mod_proc=[],
            orig_path=None,
            mod_path=None,
        )
        assert len(leverage) == 2  # 删除 I10 和 31.1
        change_types = [lc.change_type for lc in leverage]
        assert "removed" in change_types

    def test_determine_change_type_no_change(self, enumeration_engine):
        """测试确定变更类型 - 无变更。"""
        change_type = enumeration_engine._determine_change_type(None, False)
        assert change_type == ChangeType.NO_CHANGE

    def test_determine_change_type_drg(self, enumeration_engine):
        """测试确定变更类型 - DRG 变更。"""
        diff = PathDiff(drg_changed=True)
        change_type = enumeration_engine._determine_change_type(diff, True)
        assert change_type == ChangeType.DRG_CHANGED

    def test_determine_change_type_adrg(self, enumeration_engine):
        """测试确定变更类型 - ADRG 变更。"""
        diff = PathDiff(drg_changed=False, adrg_changed=True)
        change_type = enumeration_engine._determine_change_type(diff, True)
        assert change_type == ChangeType.ADRG_CHANGED

    def test_determine_change_type_path(self, enumeration_engine):
        """测试确定变更类型 - 路径变更。"""
        diff = PathDiff(drg_changed=False, adrg_changed=False)
        change_type = enumeration_engine._determine_change_type(diff, True)
        assert change_type == ChangeType.PATH_CHANGED


class TestExplanationGenerator:
    """测试人类可读解释生成器。"""

    def test_generator_initialization(self, explanation_generator):
        """测试解释生成器初始化。"""
        assert explanation_generator.causal_engine is not None

    def test_generator_without_engine(self):
        """测试无引擎的初始化。"""
        gen = ExplanationGenerator()
        assert gen.causal_engine is None

    def test_generate_no_change(self, explanation_generator, enumeration_engine):
        """测试生成无变更解释文本。"""
        result = enumeration_engine.detect_change(
            original_codes="J18.9;31.1",
            modified_codes="J18.9;31.1",
        )
        text = explanation_generator.generate(result)
        assert "无变化" in text or "无变更" in text

    def test_generate_change(self, explanation_generator, enumeration_engine):
        """测试生成变更解释文本。"""
        result = enumeration_engine.detect_change(
            original_codes="J18.9;31.1",
            modified_codes="J18.9;",
        )
        text = explanation_generator.generate(result)
        assert "变化" in text or "变更" in text

    def test_generate_with_leverage_codes(self, explanation_generator, enumeration_engine):
        """测试生成带高杠杆编码的解释文本。"""
        result = enumeration_engine.detect_change(
            original_codes="J18.9",
            modified_codes="J18.9;31.1",
        )
        text = explanation_generator.generate(result)
        assert "高杠杆" in text or "杠杆" in text

    def test_get_leverage_codes(self, explanation_generator, enumeration_engine):
        """测试获取高杠杆编码列表。"""
        result = enumeration_engine.detect_change(
            original_codes="J18.9",
            modified_codes="J18.9;31.1",
        )
        leverage = explanation_generator.get_leverage_codes(result)
        assert len(leverage) > 0
        assert leverage[0].code_type == "procedure"


class TestChangeDetectionResult:
    """测试变更检测结果数据类。"""

    def test_result_to_dict(self):
        """测试结果转换为字典。"""
        result = ChangeDetectionResult(
            original_path=None,
            modified_path=None,
            path_diff=None,
            leverage_codes=[],
            change_type=ChangeType.NO_CHANGE,
            changed=False,
        )
        d = result.to_dict()
        assert d["changed"] is False
        assert d["change_type"] == "no_change"
        assert d["leverage_codes"] == []

    def test_result_with_paths(self, causal_engine):
        """测试带路径的结果。"""
        paths = causal_engine.find_grouping_path(["J18.9"], ["31.1"])
        result = ChangeDetectionResult(
            original_path=paths[0],
            modified_path=paths[0],
            path_diff=PathDiff(drg_changed=False),
            leverage_codes=[],
            change_type=ChangeType.NO_CHANGE,
            changed=False,
        )
        d = result.to_dict()
        assert d["original_path"] is not None
        assert d["original_path"]["final_drg"] == "EJ11"


class TestIntegration:
    """集成测试。"""

    def test_full_workflow(self, enumeration_engine, explanation_generator):
        """测试完整工作流。"""
        # 场景：修改主要诊断但不导致 DRG 变化（J18.9 vs J18.8 都是 J* 诊断）
        result = enumeration_engine.detect_change(
            original_codes="J18.9;31.1",
            modified_codes="J18.8;31.1",
        )

        # J18.9 和 J18.8 都是 J* 开头的诊断，都会匹配 has_diagnosis:J* 条件
        # 所以 DRG 不会变化（都是 EJ11）
        assert result.changed is False
        assert result.change_type == ChangeType.NO_CHANGE

        # 生成解释
        explanation = explanation_generator.generate(result)
        assert isinstance(explanation, str)
        assert len(explanation) > 0
        assert "无" in explanation  # 提示无变化

        # 获取高杠杆编码（应该有：删除了 J18.9，新增了 J18.8）
        leverage = explanation_generator.get_leverage_codes(result)
        assert isinstance(leverage, list)
        assert len(leverage) == 2  # 一增一减

    def test_multiple_diagnosis_change(self, enumeration_engine):
        """测试多诊断变更场景。"""
        result = enumeration_engine.detect_change(
            original_codes="J18.9,I10",
            modified_codes="J18.9,I10,E11.9",
        )
        # 新增诊断可能导致分组变化
        added = [lc for lc in result.leverage_codes if lc.change_type == "added"]
        assert len(added) >= 1
        assert "E11.9" in [lc.code for lc in added]

    def test_procedure_change_effect(self, enumeration_engine):
        """测试手术操作变更效果。"""
        # 从有心手术变无心手术
        result1 = enumeration_engine.detect_change(
            original_codes="J18.9;31.1",
            modified_codes="J18.9;",
        )
        assert result1.changed is True

        # 从无心手术变有心手术
        result2 = enumeration_engine.detect_change(
            original_codes="J18.9;",
            modified_codes="J18.9;31.1",
        )
        assert result2.changed is True
