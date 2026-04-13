"""DRG分组规则逆向建模引擎。

基于 CHS-DRG 分组规则，将「入组条件」和「排除条件」建模为因果图谱结构：
- 节点 = 编码 + 属性（MDC/ADRG/DRG）
- 边 = 分组路径 + 条件表达式

支持规则 YAML 文件加载，主要诊断+手术操作组合的路径遍历。
"""

from __future__ import annotations

import yaml
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from dr_g_causal.exceptions import CausalGraphError, DataNotFoundError


class NodeType(Enum):
    """图谱节点类型。"""
    MDC = "mdc"      # 主要诊断大类
    ADRG = "adrg"   #  adjacent DRG 组
    DRG = "drg"      # 分组结果


class CodeType(Enum):
    """编码类型。"""
    DIAGNOSIS = "diagnosis"
    PROCEDURE = "procedure"


@dataclass
class CausalGraphNode:
    """图谱节点。

    Attributes:
        node_id: 节点唯一标识
        code: 编码（MDC编码、ADRG编码、DRG编码）
        code_type: 编码类型（诊断/手术操作）
        description: 节点描述
        node_type: 节点类型（MDC/ADRG/DRG）
        attributes: 额外属性（如权重、优先级等）
    """
    node_id: str
    code: str
    code_type: CodeType
    description: str
    node_type: NodeType
    attributes: dict[str, Any] = field(default_factory=dict)

    def __hash__(self) -> int:
        return hash(self.node_id)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, CausalGraphNode):
            return False
        return self.node_id == other.node_id


@dataclass
class CausalGraphEdge:
    """图谱边（分组路径）。

    Attributes:
        from_node: 起始节点
        to_node: 目标节点
        condition: 条件表达式（如 "has_procedure:31.1" 或 "age >= 18"）
        priority: 优先级（数值越小优先级越高）
        description: 边的描述
    """
    from_node: CausalGraphNode
    to_node: CausalGraphNode
    condition: str
    priority: int = 0
    description: str = ""

    def evaluate(self, context: dict[str, Any]) -> bool:
        """评估边条件是否满足。

        Args:
            context: 评估上下文，包含：
                - diagnosis_codes: 诊断编码列表
                - procedure_codes: 手术操作编码列表
                - age: 年龄
                - gender: 性别
                - other_info: 其他信息

        Returns:
            条件是否满足
        """
        import fnmatch

        if not self.condition or self.condition == "*":
            return True

        # 解析简单条件表达式
        # 格式: "has_diagnosis:CODE" 或 "has_procedure:CODE" 或 "age>=N" 等
        # 支持通配符: "has_diagnosis:J*" 匹配所有 J 开头的诊断
        parts = self.condition.split(":")
        if len(parts) != 2:
            return True

        cond_type, cond_value = parts[0], parts[1]

        if cond_type == "has_diagnosis":
            codes = context.get("diagnosis_codes", [])
            # 支持通配符匹配
            for code in codes:
                if fnmatch.fnmatch(code.upper(), cond_value.upper()):
                    return True
            return cond_value.upper() in [c.upper() for c in codes]
        elif cond_type == "has_procedure":
            codes = context.get("procedure_codes", [])
            for code in codes:
                if fnmatch.fnmatch(code.upper(), cond_value.upper()):
                    return True
            return cond_value.upper() in [c.upper() for c in codes]
        elif cond_type == "age >=":
            try:
                return context.get("age", 0) >= int(cond_value)
            except ValueError:
                return False
        elif cond_type == "age <=":
            try:
                return context.get("age", 0) <= int(cond_value)
            except ValueError:
                return False
        elif cond_type == "gender":
            return context.get("gender", "") == cond_value
        elif cond_type == "not_has_diagnosis":
            codes = context.get("diagnosis_codes", [])
            for code in codes:
                if fnmatch.fnmatch(code.upper(), cond_value.upper()):
                    return False
            return cond_value.upper() not in [c.upper() for c in codes]
        elif cond_type == "not_has_procedure":
            codes = context.get("procedure_codes", [])
            for code in codes:
                if fnmatch.fnmatch(code.upper(), cond_value.upper()):
                    return False
            return cond_value.upper() not in [c.upper() for c in codes]

        return True


@dataclass
class PathSegment:
    """分组路径片段。

    Attributes:
        from_node: 起始节点
        to_node: 目标节点
        edge: 边
        condition_met: 条件是否满足
    """
    from_node: CausalGraphNode
    to_node: CausalGraphNode
    edge: CausalGraphEdge
    condition_met: bool = True


@dataclass
class GroupingPath:
    """分组路径。

    Attributes:
        segments: 路径片段列表
        final_drg: 最终 DRG 编码
        is_complete: 路径是否完整
    """
    segments: list[PathSegment] = field(default_factory=list)
    final_drg: str = ""
    is_complete: bool = False

    def to_dict(self) -> dict[str, Any]:
        """转换为字典格式。"""
        return {
            "segments": [
                {
                    "from": seg.from_node.node_id,
                    "to": seg.to_node.node_id,
                    "condition": seg.edge.condition,
                    "condition_met": seg.condition_met,
                }
                for seg in self.segments
            ],
            "final_drg": self.final_drg,
            "is_complete": self.is_complete,
        }


class CausalGraphEngine:
    """DRG分组规则因果图谱引擎。

    将 DRG 分组规则逆向建模为因果图谱，支持：
    - 从 YAML 文件加载分组规则
    - 构建因果图谱
    - 查找分组路径
    - 确定 MDC、ADRG、DRG
    """

    def __init__(self):
        """初始化因果图谱引擎。"""
        self.nodes: dict[str, CausalGraphNode] = {}
        self.edges: list[CausalGraphEdge] = []
        self.mdc_nodes: dict[str, CausalGraphNode] = {}  # MDC code -> node
        self.adrg_nodes: dict[str, CausalGraphNode] = {}  # ADRG code -> node
        self.drg_nodes: dict[str, CausalGraphNode] = {}   # DRG code -> node
        self.rules_loaded: bool = False
        self._yaml_data: dict[str, Any] = {}

    def load_rules_from_yaml(self, yaml_path: str | Path) -> None:
        """从 YAML 文件加载分组规则。

        Args:
            yaml_path: YAML 规则文件路径

        Raises:
            DataNotFoundError: 文件不存在
            CausalGraphError: YAML 格式错误
        """
        yaml_path = Path(yaml_path)
        if not yaml_path.exists():
            raise DataNotFoundError(f"规则文件不存在: {yaml_path}")

        try:
            with open(yaml_path, "r", encoding="utf-8") as f:
                self._yaml_data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise CausalGraphError(f"YAML 格式错误: {e}")

        self.build_graph()
        self.rules_loaded = True

    def load_rules_from_dict(self, rules_data: dict[str, Any]) -> None:
        """从字典加载分组规则（用于测试）。

        Args:
            rules_data: 分组规则字典
        """
        self._yaml_data = rules_data
        self.build_graph()
        self.rules_loaded = True

    def build_graph(self) -> None:
        """从加载的规则构建因果图谱。"""
        if not self._yaml_data:
            return

        # 清空现有图谱
        self.nodes.clear()
        self.edges.clear()
        self.mdc_nodes.clear()
        self.adrg_nodes.clear()
        self.drg_nodes.clear()

        # 解析规则数据
        rules = self._yaml_data.get("rules", [])

        for rule in rules:
            mdc_code = rule.get("mdc_code", "")
            mdc_name = rule.get("mdc_name", "")
            adrg_code = rule.get("adrg_code", "")
            adrg_name = rule.get("adrg_name", "")
            drg_code = rule.get("drg_code", "")
            drg_name = rule.get("drg_name", "")

            # 创建 MDC 节点
            mdc_node = CausalGraphNode(
                node_id=f"MDC_{mdc_code}",
                code=mdc_code,
                code_type=CodeType.DIAGNOSIS,
                description=mdc_name,
                node_type=NodeType.MDC,
                attributes=rule.get("mdc_attributes", {}),
            )
            self._add_node(mdc_node)
            self.mdc_nodes[mdc_code] = mdc_node

            # 创建 ADRG 节点
            adrg_node = CausalGraphNode(
                node_id=f"ADRG_{adrg_code}",
                code=adrg_code,
                code_type=CodeType.DIAGNOSIS,
                description=adrg_name,
                node_type=NodeType.ADRG,
                attributes=rule.get("adrg_attributes", {}),
            )
            self._add_node(adrg_node)
            self.adrg_nodes[adrg_code] = adrg_node

            # 创建 DRG 节点
            drg_node = CausalGraphNode(
                node_id=f"DRG_{drg_code}",
                code=drg_code,
                code_type=CodeType.DIAGNOSIS,
                description=drg_name,
                node_type=NodeType.DRG,
                attributes=rule.get("drg_attributes", {}),
            )
            self._add_node(drg_node)
            self.drg_nodes[drg_code] = drg_node

            # 创建边: MDC -> ADRG
            mdc_to_adrg_condition = rule.get("mdc_to_adrg_condition", "*")
            mdc_to_adrg_priority = rule.get("mdc_to_adrg_priority", 0)
            edge1 = CausalGraphEdge(
                from_node=mdc_node,
                to_node=adrg_node,
                condition=mdc_to_adrg_condition,
                priority=mdc_to_adrg_priority,
                description=f"{mdc_code} -> {adrg_code}",
            )
            self.edges.append(edge1)

            # 创建边: ADRG -> DRG
            adrg_to_drg_condition = rule.get("adrg_to_drg_condition", "*")
            adrg_to_drg_priority = rule.get("adrg_to_drg_priority", 0)
            edge2 = CausalGraphEdge(
                from_node=adrg_node,
                to_node=drg_node,
                condition=adrg_to_drg_condition,
                priority=adrg_to_drg_priority,
                description=f"{adrg_code} -> {drg_code}",
            )
            self.edges.append(edge2)

    def _add_node(self, node: CausalGraphNode) -> None:
        """添加节点到图谱。"""
        if node.node_id not in self.nodes:
            self.nodes[node.node_id] = node

    def get_mdc(self, diagnosis_code: str) -> str:
        """根据主要诊断确定 MDC。

        Args:
            diagnosis_code: 主要诊断编码（ICD-10）

        Returns:
            MDC 编码，如果未找到则返回空字符串
        """
        if not self.rules_loaded:
            return ""

        # 获取诊断编码的首字母来确定 MDC
        # 在真实 CHS-DRG 中，MDC 根据诊断编码的首字母分组
        # 这里使用简化逻辑：直接查找匹配的 MDC
        first_char = diagnosis_code[0].upper() if diagnosis_code else ""

        for mdc_code, mdc_node in self.mdc_nodes.items():
            # 检查 MDC 是否与首字母匹配
            # 简化处理：假设 MDC 的首字母与诊断编码首字母对应
            if mdc_code.startswith(first_char) or first_char in mdc_code:
                return mdc_code

        # 如果没有匹配，返回第一个 MDC（默认）
        if self.mdc_nodes:
            return list(self.mdc_nodes.keys())[0]

        return ""

    def get_adrg(
        self,
        mdc: str,
        diagnosis_codes: list[str],
        procedure_codes: list[str],
    ) -> list[str]:
        """确定 ADRG。

        Args:
            mdc: MDC 编码
            diagnosis_codes: 诊断编码列表
            procedure_codes: 手术操作编码列表

        Returns:
            匹配的 ADRG 编码列表
        """
        if not self.rules_loaded:
            return []

        context = {
            "diagnosis_codes": diagnosis_codes,
            "procedure_codes": procedure_codes,
        }

        matching_adrgs = []

        # 查找从指定 MDC 出发的 ADRG 边
        for edge in self.edges:
            if (edge.from_node.node_type == NodeType.MDC and
                edge.from_node.code == mdc and
                edge.to_node.node_type == NodeType.ADRG):

                if edge.evaluate(context):
                    matching_adrgs.append(edge.to_node.code)

        return matching_adrgs

    def get_drg(
        self,
        adrg: str,
        diagnosis_codes: list[str],
        procedure_codes: list[str],
        age: int = 0,
        gender: str = "",
    ) -> list[str]:
        """确定 DRG。

        Args:
            adrg: ADRG 编码
            diagnosis_codes: 诊断编码列表
            procedure_codes: 手术操作编码列表
            age: 年龄
            gender: 性别

        Returns:
            匹配的 DRG 编码列表
        """
        if not self.rules_loaded:
            return []

        context = {
            "diagnosis_codes": diagnosis_codes,
            "procedure_codes": procedure_codes,
            "age": age,
            "gender": gender,
        }

        matching_drgs = []

        # 查找从指定 ADRG 出发的 DRG 边
        for edge in self.edges:
            if (edge.from_node.node_type == NodeType.ADRG and
                edge.from_node.code == adrg and
                edge.to_node.node_type == NodeType.DRG):

                if edge.evaluate(context):
                    matching_drgs.append(edge.to_node.code)

        return matching_drgs

    def find_grouping_path(
        self,
        diagnosis_codes: list[str],
        procedure_codes: list[str],
        age: int = 0,
        gender: str = "",
    ) -> list[GroupingPath]:
        """查找分组路径。

        Args:
            diagnosis_codes: 诊断编码列表（第一个为主诊断）
            procedure_codes: 手术操作编码列表
            age: 年龄
            gender: 性别

        Returns:
            分组路径列表
        """
        if not self.rules_loaded or not diagnosis_codes:
            return []

        main_diagnosis = diagnosis_codes[0]
        other_diagnoses = diagnosis_codes[1:] if len(diagnosis_codes) > 1 else []
        all_diagnoses = diagnosis_codes

        context = {
            "diagnosis_codes": all_diagnoses,
            "procedure_codes": procedure_codes,
            "age": age,
            "gender": gender,
        }

        paths: list[GroupingPath] = []

        # Step 1: 确定 MDC
        mdc = self.get_mdc(main_diagnosis)
        if not mdc:
            return []

        mdc_node = self.mdc_nodes.get(mdc)
        if not mdc_node:
            return []

        # Step 2: 确定 ADRG
        adrgs = self.get_adrg(mdc, all_diagnoses, procedure_codes)
        if not adrgs:
            # 没有匹配的 ADRG，尝试没有手术操作的路径
            adrgs = self.get_adrg(mdc, all_diagnoses, [])
            if not adrgs:
                return []

        # Step 3: 对每个 ADRG 确定 DRG
        for adrg_code in adrgs:
            adrg_node = self.adrg_nodes.get(adrg_code)
            if not adrg_node:
                continue

            # 查找 MDC -> ADRG 的边
            mdc_adrg_edge = None
            for edge in self.edges:
                if (edge.from_node == mdc_node and
                    edge.to_node == adrg_node):
                    mdc_adrg_edge = edge
                    break

            if not mdc_adrg_edge:
                continue

            # 检查条件
            if not mdc_adrg_edge.evaluate(context):
                continue

            # 尝试确定 DRG
            drgs = self.get_drg(adrg_code, all_diagnoses, procedure_codes, age, gender)

            if drgs:
                for drg_code in drgs:
                    drg_node = self.drg_nodes.get(drg_code)
                    if not drg_node:
                        continue

                    # 查找 ADRG -> DRG 的边
                    adrg_drg_edge = None
                    for edge in self.edges:
                        if (edge.from_node == adrg_node and
                            edge.to_node == drg_node):
                            adrg_drg_edge = edge
                            break

                    if adrg_drg_edge and adrg_drg_edge.evaluate(context):
                        path = GroupingPath(
                            segments=[
                                PathSegment(
                                    from_node=mdc_node,
                                    to_node=adrg_node,
                                    edge=mdc_adrg_edge,
                                    condition_met=True,
                                ),
                                PathSegment(
                                    from_node=adrg_node,
                                    to_node=drg_node,
                                    edge=adrg_drg_edge,
                                    condition_met=True,
                                ),
                            ],
                            final_drg=drg_code,
                            is_complete=True,
                        )
                        paths.append(path)
            else:
                # 没有匹配的 DRG，路径到 ADRG 为止
                path = GroupingPath(
                    segments=[
                        PathSegment(
                            from_node=mdc_node,
                            to_node=adrg_node,
                            edge=mdc_adrg_edge,
                            condition_met=True,
                        ),
                    ],
                    final_drg=adrg_code,
                    is_complete=False,
                )
                paths.append(path)

        return paths

    def get_all_nodes(self) -> list[CausalGraphNode]:
        """获取所有节点。"""
        return list(self.nodes.values())

    def get_all_edges(self) -> list[CausalGraphEdge]:
        """获取所有边。"""
        return self.edges

    def get_graph_summary(self) -> dict[str, Any]:
        """获取图谱摘要。"""
        return {
            "total_nodes": len(self.nodes),
            "mdc_count": len(self.mdc_nodes),
            "adrg_count": len(self.adrg_nodes),
            "drg_count": len(self.drg_nodes),
            "total_edges": len(self.edges),
            "rules_loaded": self.rules_loaded,
        }
