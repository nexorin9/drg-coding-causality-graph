"""Pydantic 模型定义。

定义 API 请求和响应的数据模型。
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    """单编码对查询请求。"""
    original_codes: str = Field(..., description="原始编码（格式：主诊断,其他诊断;手术1,手术2）")
    modified_codes: str = Field(..., description="修改后编码（格式：主诊断,其他诊断;手术1,手术2）")
    age: int = Field(default=0, description="年龄")
    gender: str = Field(default="", description="性别")
    record_id: str = Field(default="", description="病案号")


class LeverageCodeModel(BaseModel):
    """高杠杆编码模型。"""
    code: str
    code_type: str
    change_type: str
    impact_score: float
    description: str


class PathDiffModel(BaseModel):
    """路径差异模型。"""
    drg_changed: bool
    mdc_changed: bool
    adrg_changed: bool
    condition_changes: list[dict[str, Any]]


class GroupingPathModel(BaseModel):
    """分组路径模型。"""
    segments: list[dict[str, Any]]
    final_drg: str
    is_complete: bool


class RiskScoreResultModel(BaseModel):
    """风险评分结果模型。"""
    score: float
    level: str
    leverage_codes: list[LeverageCodeModel]
    historical_prob: float
    explanation: str
    record_id: str
    change_type: str
    adverse_drg_change: bool


class QueryResponse(BaseModel):
    """单编码对查询响应。"""
    success: bool
    original_path: GroupingPathModel | None
    modified_path: GroupingPathModel | None
    path_diff: PathDiffModel | None
    leverage_codes: list[LeverageCodeModel]
    change_type: str
    changed: bool
    risk_score: RiskScoreResultModel | None
    error: str | None = None


class BatchItem(BaseModel):
    """批量处理单项。"""
    original_codes: str
    modified_codes: str
    age: int = 0
    gender: str = ""
    record_id: str = ""


class BatchRequest(BaseModel):
    """批量处理请求。"""
    items: list[BatchItem] = Field(..., description="批量处理项列表")


class BatchResultItem(BaseModel):
    """批量处理结果项。"""
    record_id: str
    original_codes: str
    modified_codes: str
    risk_score: RiskScoreResultModel | None
    error: str | None = None


class BatchResponse(BaseModel):
    """批量处理响应。"""
    success: bool
    total: int
    processed: int
    results: list[BatchResultItem]
    risk_distribution: dict[str, int] | None = None
    average_score: float | None = None
    cache_stats: dict[str, Any] | None = None  # 缓存命中率统计
    error: str | None = None


class DeptRiskItem(BaseModel):
    """科室风险项。"""
    dept: str
    total_cases: int
    high_risk_count: int
    medium_risk_count: int
    low_risk_count: int
    average_score: float
    high_risk_codes: list[str]


class DeptRiskResponse(BaseModel):
    """科室风险看板响应。"""
    success: bool
    depts: list[DeptRiskItem]
    total_cases: int
    overall_distribution: dict[str, int]
    error: str | None = None


class HealthResponse(BaseModel):
    """健康检查响应。"""
    status: str
    version: str
    rules_loaded: bool
    graph_summary: dict[str, Any] | None = None


class DeptRiskSummaryModel(BaseModel):
    """科室风险汇总模型。"""
    dept: str
    total_cases: int
    high_risk_count: int
    medium_risk_count: int
    low_risk_count: int
    average_score: float
    high_risk_codes: list[str]


class DailyRiskScoreModel(BaseModel):
    """每日风险评分模型。"""
    date: str
    score: float
    high_count: int
    medium_count: int
    low_count: int


class DeptTrendResponse(BaseModel):
    """科室风险趋势响应。"""
    success: bool
    dept: str
    trend: list[DailyRiskScoreModel]
    error: str | None = None


class ErrorResponse(BaseModel):
    """错误响应模型。"""
    error: str
    code: str
    details: dict[str, Any] | None = None


class BatchStatusResponse(BaseModel):
    """批量任务状态响应。"""
    task_id: str
    status: str  # "pending" | "processing" | "completed" | "failed"
    total: int
    processed: int
    progress: float  # 0.0 - 100.0
    results: list[BatchResultItem] | None = None
    risk_distribution: dict[str, int] | None = None
    average_score: float | None = None
    cache_stats: dict[str, Any] | None = None  # 缓存命中率统计
    error: str | None = None
