"""
dr_g_causal - DRG编码因果图谱与变更风险预测系统

将DRG/ADRG分组规则逆向建模为因果图谱，输入病案首页编码组合，
枚举分组路径，识别「高杠杆编码」，输出变更风险清单和解释性文本。
"""

from dr_g_causal.__version__ import __version__
from dr_g_causal.config import DEFAULT_CONFIG, load_config
from dr_g_causal.data_loader import (
    DataLoader,
    MedicalRecord,
    generate_simulated_data,
)
from dr_g_causal.exceptions import (
    CausalGraphError,
    DataNotFoundError,
    InvalidCodeError,
    InvalidInputError,
    NetworkError,
)
from dr_g_causal.causal_graph_engine import (
    CausalGraphEngine,
    CausalGraphNode,
    CausalGraphEdge,
    NodeType,
    CodeType,
    PathSegment,
    GroupingPath,
)

__all__ = [
    "__version__",
    "DEFAULT_CONFIG",
    "load_config",
    "CausalGraphError",
    "DataNotFoundError",
    "InvalidCodeError",
    "InvalidInputError",
    "NetworkError",
    "DataLoader",
    "MedicalRecord",
    "generate_simulated_data",
    "CausalGraphEngine",
    "CausalGraphNode",
    "CausalGraphEdge",
    "NodeType",
    "CodeType",
    "PathSegment",
    "GroupingPath",
]
