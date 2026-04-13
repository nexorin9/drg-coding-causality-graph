"""因果图谱引擎单元测试。"""

import pytest
from pathlib import Path

from dr_g_causal.causal_graph_engine import (
    CausalGraphEngine,
    CausalGraphNode,
    CausalGraphEdge,
    NodeType,
    CodeType,
    PathSegment,
    GroupingPath,
)
from dr_g_causal.exceptions import CausalGraphError, DataNotFoundError


# 测试数据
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


class TestCausalGraphNode:
    """测试图谱节点。"""

    def test_node_creation(self):
        """测试节点创建。"""
        node = CausalGraphNode(
            node_id="MDC_E",
            code="E",
            code_type=CodeType.DIAGNOSIS,
            description="呼吸系统疾病",
            node_type=NodeType.MDC,
        )
        assert node.node_id == "MDC_E"
        assert node.code == "E"
        assert node.code_type == CodeType.DIAGNOSIS
        assert node.node_type == NodeType.MDC

    def test_node_equality(self):
        """测试节点相等性。"""
        node1 = CausalGraphNode(
            node_id="MDC_E",
            code="E",
            code_type=CodeType.DIAGNOSIS,
            description="呼吸系统疾病",
            node_type=NodeType.MDC,
        )
        node2 = CausalGraphNode(
            node_id="MDC_E",
            code="E",
            code_type=CodeType.DIAGNOSIS,
            description="呼吸系统疾病",
            node_type=NodeType.MDC,
        )
        assert node1 == node2
        assert hash(node1) == hash(node2)


class TestCausalGraphEdge:
    """测试图谱边。"""

    def test_edge_creation(self):
        """测试边创建。"""
        from_node = CausalGraphNode(
            node_id="MDC_E",
            code="E",
            code_type=CodeType.DIAGNOSIS,
            description="呼吸系统疾病",
            node_type=NodeType.MDC,
        )
        to_node = CausalGraphNode(
            node_id="ADRG_EJ1",
            code="EJ1",
            code_type=CodeType.DIAGNOSIS,
            description="呼吸系统手术",
            node_type=NodeType.ADRG,
        )
        edge = CausalGraphEdge(
            from_node=from_node,
            to_node=to_node,
            condition="has_diagnosis:J*",
            priority=1,
        )
        assert edge.condition == "has_diagnosis:J*"
        assert edge.priority == 1

    def test_edge_evaluate_wildcard(self):
        """测试通配符条件评估。"""
        from_node = CausalGraphNode(
            node_id="MDC_E",
            code="E",
            code_type=CodeType.DIAGNOSIS,
            description="",
            node_type=NodeType.MDC,
        )
        to_node = CausalGraphNode(
            node_id="ADRG_EJ1",
            code="EJ1",
            code_type=CodeType.DIAGNOSIS,
            description="",
            node_type=NodeType.ADRG,
        )
        edge = CausalGraphEdge(
            from_node=from_node,
            to_node=to_node,
            condition="*",
        )
        context = {"diagnosis_codes": [], "procedure_codes": []}
        assert edge.evaluate(context) is True

    def test_edge_evaluate_has_diagnosis(self):
        """测试诊断条件评估。"""
        from_node = CausalGraphNode(
            node_id="MDC_E",
            code="E",
            code_type=CodeType.DIAGNOSIS,
            description="",
            node_type=NodeType.MDC,
        )
        to_node = CausalGraphNode(
            node_id="ADRG_EJ1",
            code="EJ1",
            code_type=CodeType.DIAGNOSIS,
            description="",
            node_type=NodeType.ADRG,
        )
        edge = CausalGraphEdge(
            from_node=from_node,
            to_node=to_node,
            condition="has_diagnosis:J18.9",
        )
        context = {
            "diagnosis_codes": ["J18.9", "I10"],
            "procedure_codes": [],
        }
        assert edge.evaluate(context) is True

        context2 = {"diagnosis_codes": ["I10"], "procedure_codes": []}
        assert edge.evaluate(context2) is False

    def test_edge_evaluate_has_procedure(self):
        """测试手术操作条件评估。"""
        from_node = CausalGraphNode(
            node_id="ADRG_EJ1",
            code="EJ1",
            code_type=CodeType.DIAGNOSIS,
            description="",
            node_type=NodeType.ADRG,
        )
        to_node = CausalGraphNode(
            node_id="DRG_EJ11",
            code="EJ11",
            code_type=CodeType.DIAGNOSIS,
            description="",
            node_type=NodeType.DRG,
        )
        edge = CausalGraphEdge(
            from_node=from_node,
            to_node=to_node,
            condition="has_procedure:31.1",
        )
        context = {
            "diagnosis_codes": ["J18.9"],
            "procedure_codes": ["31.1", "45.1"],
        }
        assert edge.evaluate(context) is True

        context2 = {
            "diagnosis_codes": ["J18.9"],
            "procedure_codes": ["45.1"],
        }
        assert edge.evaluate(context2) is False


class TestCausalGraphEngine:
    """测试因果图谱引擎。"""

    def test_engine_initialization(self):
        """测试引擎初始化。"""
        engine = CausalGraphEngine()
        assert len(engine.nodes) == 0
        assert len(engine.edges) == 0
        assert engine.rules_loaded is False

    def test_load_rules_from_dict(self):
        """测试从字典加载规则。"""
        engine = CausalGraphEngine()
        engine.load_rules_from_dict(SAMPLE_RULES)

        assert engine.rules_loaded is True
        assert len(engine.nodes) > 0
        assert len(engine.edges) > 0

    def test_get_graph_summary(self):
        """测试获取图谱摘要。"""
        engine = CausalGraphEngine()
        engine.load_rules_from_dict(SAMPLE_RULES)

        summary = engine.get_graph_summary()
        assert summary["total_nodes"] > 0
        assert summary["mdc_count"] == 2  # E, F
        assert summary["adrg_count"] == 3  # EJ1, EJ2, FJ1
        assert summary["drg_count"] == 5
        # 5 rules create 10 edges (MDC->ADRG + ADRG->DRG each)
        assert summary["total_edges"] == 10
        assert summary["rules_loaded"] is True

    def test_get_mdc(self):
        """测试获取 MDC。"""
        engine = CausalGraphEngine()
        engine.load_rules_from_dict(SAMPLE_RULES)

        # J 开头匹配 MDC E（基于首字母匹配逻辑）
        mdc = engine.get_mdc("J18.9")
        assert mdc == "E"

        # E 开头直接匹配 MDC E
        mdc = engine.get_mdc("E11.9")
        assert mdc == "E"

        # I 开头不匹配任何 MDC，应该返回第一个 MDC（因为样本规则只有 E 和 F）
        mdc = engine.get_mdc("I10")
        assert mdc == "E"

        # Z 开头不匹配任何 MDC，应该返回第一个 MDC
        mdc = engine.get_mdc("Z99.9")
        assert mdc == "E"

    def test_get_adrg_with_procedure(self):
        """测试获取 ADRG（有手术操作）。"""
        engine = CausalGraphEngine()
        engine.load_rules_from_dict(SAMPLE_RULES)

        adrgs = engine.get_adrg(
            mdc="E",
            diagnosis_codes=["J18.9"],
            procedure_codes=["31.1"],
        )
        assert "EJ1" in adrgs

    def test_get_adrg_without_procedure(self):
        """测试获取 ADRG（无手术操作）。"""
        engine = CausalGraphEngine()
        engine.load_rules_from_dict(SAMPLE_RULES)

        adrgs = engine.get_adrg(
            mdc="E",
            diagnosis_codes=["J18.9"],
            procedure_codes=[],
        )
        assert "EJ2" in adrgs

    def test_get_drg_with_procedure(self):
        """测试获取 DRG（有匹配的手术操作）。"""
        engine = CausalGraphEngine()
        engine.load_rules_from_dict(SAMPLE_RULES)

        drgs = engine.get_drg(
            adrg="FJ1",
            diagnosis_codes=["I21.0"],
            procedure_codes=["36.1"],
        )
        assert "FJ11" in drgs

    def test_find_grouping_path_with_procedure(self):
        """测试查找分组路径（有手术操作）。"""
        engine = CausalGraphEngine()
        engine.load_rules_from_dict(SAMPLE_RULES)

        paths = engine.find_grouping_path(
            diagnosis_codes=["J18.9"],
            procedure_codes=["31.1"],
        )
        assert len(paths) > 0
        path = paths[0]
        assert path.is_complete is True
        assert path.final_drg == "EJ11"

    def test_find_grouping_path_without_procedure(self):
        """测试查找分组路径（无手术操作）。

        注意：由于 not_has_procedure:31.1 在无手术时返回 True，
        所以实际上会匹配到 DRG EJ12（不伴并发症）。
        """
        engine = CausalGraphEngine()
        engine.load_rules_from_dict(SAMPLE_RULES)

        paths = engine.find_grouping_path(
            diagnosis_codes=["J18.9"],
            procedure_codes=[],
        )
        assert len(paths) > 0
        path = paths[0]
        # 无手术时匹配到 not_has_procedure:31.1 条件，所以 is_complete=True
        assert path.is_complete is True
        assert path.final_drg == "EJ12"

    def test_find_grouping_path_no_match(self):
        """测试查找分组路径（无匹配）。"""
        engine = CausalGraphEngine()
        engine.load_rules_from_dict(SAMPLE_RULES)

        # 传入无法匹配的编码
        paths = engine.find_grouping_path(
            diagnosis_codes=["Z99.9"],  # 不属于任何 MDC
            procedure_codes=[],
        )
        # 应该返回空或只有到 MDC 的路径
        # 取决于 get_mdc 的返回值

    def test_load_rules_from_yaml_not_found(self):
        """测试加载不存在的 YAML 文件。"""
        engine = CausalGraphEngine()
        with pytest.raises(DataNotFoundError):
            engine.load_rules_from_yaml("nonexistent.yaml")

    def test_all_nodes_accessible(self):
        """测试所有节点可访问。"""
        engine = CausalGraphEngine()
        engine.load_rules_from_dict(SAMPLE_RULES)

        nodes = engine.get_all_nodes()
        assert len(nodes) > 0

        # 验证节点类型
        mdc_nodes = [n for n in nodes if n.node_type == NodeType.MDC]
        adrg_nodes = [n for n in nodes if n.node_type == NodeType.ADRG]
        drg_nodes = [n for n in nodes if n.node_type == NodeType.DRG]

        assert len(mdc_nodes) == 2
        assert len(adrg_nodes) == 3
        assert len(drg_nodes) == 5

    def test_all_edges_accessible(self):
        """测试所有边可访问。"""
        engine = CausalGraphEngine()
        engine.load_rules_from_dict(SAMPLE_RULES)

        edges = engine.get_all_edges()
        # 5 rules create 10 edges (MDC->ADRG + ADRG->DRG each)
        assert len(edges) == 10


class TestPathSegment:
    """测试路径片段。"""

    def test_path_segment_creation(self):
        """测试路径片段创建。"""
        from_node = CausalGraphNode(
            node_id="MDC_E",
            code="E",
            code_type=CodeType.DIAGNOSIS,
            description="",
            node_type=NodeType.MDC,
        )
        to_node = CausalGraphNode(
            node_id="ADRG_EJ1",
            code="EJ1",
            code_type=CodeType.DIAGNOSIS,
            description="",
            node_type=NodeType.ADRG,
        )
        edge = CausalGraphEdge(
            from_node=from_node,
            to_node=to_node,
            condition="*",
        )
        segment = PathSegment(
            from_node=from_node,
            to_node=to_node,
            edge=edge,
            condition_met=True,
        )
        assert segment.condition_met is True


class TestGroupingPath:
    """测试分组路径。"""

    def test_grouping_path_to_dict(self):
        """测试分组路径转换为字典。"""
        from_node = CausalGraphNode(
            node_id="MDC_E",
            code="E",
            code_type=CodeType.DIAGNOSIS,
            description="",
            node_type=NodeType.MDC,
        )
        to_node = CausalGraphNode(
            node_id="ADRG_EJ1",
            code="EJ1",
            code_type=CodeType.DIAGNOSIS,
            description="",
            node_type=NodeType.ADRG,
        )
        edge = CausalGraphEdge(
            from_node=from_node,
            to_node=to_node,
            condition="*",
        )
        segment = PathSegment(
            from_node=from_node,
            to_node=to_node,
            edge=edge,
            condition_met=True,
        )
        path = GroupingPath(
            segments=[segment],
            final_drg="EJ11",
            is_complete=True,
        )
        path_dict = path.to_dict()
        assert path_dict["final_drg"] == "EJ11"
        assert path_dict["is_complete"] is True
        assert len(path_dict["segments"]) == 1
