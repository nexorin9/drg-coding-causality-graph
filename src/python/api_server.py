"""DRG编码因果图谱 FastAPI 服务。

提供 REST API 端点：
- /query: 单编码对查询
- /batch: 批量处理
- /depts: 科室风险看板
- /health: 健康检查
"""

from __future__ import annotations

import os
import sys
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# 添加 src/python 到路径
src_python = Path(__file__).parent
sys.path.insert(0, str(src_python))

from dr_g_causal import __version__
from dr_g_causal.causal_graph_engine import CausalGraphEngine
from dr_g_causal.data_loader import DataLoader
from dr_g_causal.enumeration_engine import EnumerationEngine
from dr_g_causal.exceptions import (
    CausalGraphError,
    DataNotFoundError,
    InvalidInputError,
    InvalidCodeError,
    NetworkError,
)
from dr_g_causal.models import (
    BatchItem,
    BatchRequest,
    BatchResponse,
    BatchResultItem,
    BatchStatusResponse,
    DeptRiskItem,
    DeptRiskResponse,
    DeptTrendResponse,
    ErrorResponse,
    GroupingPathModel,
    HealthResponse,
    LeverageCodeModel,
    PathDiffModel,
    QueryRequest,
    QueryResponse,
    RiskScoreResultModel,
)
from dr_g_causal.risk_scorer import DeptAggregator, RiskLevel, RiskScorer
from dr_g_causal.enumeration_engine import get_cache_manager


def _make_error_response(
    error: str,
    code: str,
    details: dict | None = None,
    status_code: int = 400
) -> JSONResponse:
    """创建统一格式的错误响应。

    Args:
        error: 错误信息
        code: 错误代码
        details: 详细信息
        status_code: HTTP 状态码

    Returns:
        JSONResponse
    """
    return JSONResponse(
        status_code=status_code,
        content=ErrorResponse(
            error=error,
            code=code,
            details=details,
        ).model_dump()
    )


# 全局引擎实例
_causal_engine: CausalGraphEngine | None = None
_enumeration_engine: EnumerationEngine | None = None
_risk_scorer: RiskScorer | None = None
_data_loader: DataLoader | None = None
_dept_aggregator: DeptAggregator | None = None
_engines_initialized: bool = False

# 批量任务存储：task_id -> {status, total, processed, results, risk_distribution, average_score, error, created_at}
_batch_tasks: dict[str, dict] = {}
_BATCH_TASK_TTL = timedelta(minutes=30)


def _cleanup_expired_tasks() -> None:
    """清理过期的批量任务。"""
    global _batch_tasks
    now = datetime.now()
    expired = [
        task_id for task_id, task in _batch_tasks.items()
        if now - task["created_at"] > _BATCH_TASK_TTL
    ]
    for task_id in expired:
        del _batch_tasks[task_id]


def _submit_batch_task(request: BatchRequest) -> str:
    """提交批量任务并返回 task_id。"""
    global _batch_tasks
    task_id = str(uuid.uuid4())
    _batch_tasks[task_id] = {
        "status": "pending",
        "total": len(request.items),
        "processed": 0,
        "results": [],
        "risk_distribution": {"high": 0, "medium": 0, "low": 0},
        "average_score": 0.0,
        "error": None,
        "created_at": datetime.now(),
    }
    return task_id


def _process_batch_task(task_id: str, request: BatchRequest) -> None:
    """后台处理批量任务。"""
    global _batch_tasks, _enumeration_engine, _risk_scorer

    task = _batch_tasks.get(task_id)
    if not task:
        return

    task["status"] = "processing"
    results: list[BatchResultItem] = []
    risk_scores: list = []

    try:
        for i, item in enumerate(request.items):
            try:
                # 检测变更
                change_result = _enumeration_engine.detect_change(
                    original_codes=item.original_codes,
                    modified_codes=item.modified_codes,
                    age=item.age,
                    gender=item.gender,
                )

                # 创建临时病案记录
                from dr_g_causal.data_loader import MedicalRecord

                record = MedicalRecord(
                    record_id=item.record_id or f"TEMP_{i}",
                    main_diagnosis=item.original_codes.split(";")[0].split(",")[0],
                    age=item.age,
                    gender=item.gender,
                )

                # 计算风险评分
                risk_result = _risk_scorer.calculate(record, change_result)
                risk_scores.append(risk_result)

                results.append(BatchResultItem(
                    record_id=item.record_id or f"IDX{i}",
                    original_codes=item.original_codes,
                    modified_codes=item.modified_codes,
                    risk_score=_convert_risk_result(risk_result),
                    error=None,
                ))

            except Exception as e:
                results.append(BatchResultItem(
                    record_id=item.record_id or f"IDX{i}",
                    original_codes=item.original_codes,
                    modified_codes=item.modified_codes,
                    risk_score=None,
                    error=str(e),
                ))

            task["processed"] = i + 1

        # 计算统计信息
        distribution = {"high": 0, "medium": 0, "low": 0}
        total_score = 0.0
        valid_count = 0

        for rs in risk_scores:
            if rs:
                distribution[rs.level.value] += 1
                total_score += rs.score
                valid_count += 1

        avg_score = total_score / valid_count if valid_count > 0 else 0.0

        task["results"] = results
        task["risk_distribution"] = distribution
        task["average_score"] = round(avg_score, 2)
        task["status"] = "completed"

    except Exception as e:
        task["status"] = "failed"
        task["error"] = str(e)


def _get_default_rules_path() -> str:
    """获取默认 DRG 规则文件路径。"""
    # 优先从环境变量获取
    env_path = os.environ.get("DRG_RULES_PATH")
    if env_path and Path(env_path).exists():
        return env_path

    # 尝试相对于 api_server.py 的路径
    api_server_dir = Path(__file__).parent
    default_path = api_server_dir / "data" / "drg_rules_sample.yaml"
    if default_path.exists():
        return str(default_path)

    # 尝试项目根目录
    project_root = api_server_dir.parent.parent
    yaml_path = project_root / "data" / "drg_rules_sample.yaml"
    if yaml_path.exists():
        return str(yaml_path)

    return ""


def _get_default_data_path() -> str:
    """获取默认数据文件路径。"""
    api_server_dir = Path(__file__).parent
    default_path = api_server_dir / "data" / "sample_records.json"
    if default_path.exists():
        return str(default_path)

    project_root = api_server_dir.parent.parent
    json_path = project_root / "data" / "sample_records.json"
    if json_path.exists():
        return str(json_path)

    return ""


def _init_engines(rules_path: str | None = None, data_path: str | None = None) -> None:
    """初始化引擎实例。"""
    global _causal_engine, _enumeration_engine, _risk_scorer, _data_loader, _dept_aggregator

    rules_path = rules_path or _get_default_rules_path()
    data_path = data_path or _get_default_data_path()

    _causal_engine = CausalGraphEngine()
    if rules_path and Path(rules_path).exists():
        _causal_engine.load_rules_from_yaml(rules_path)
    else:
        # 加载内置示例规则
        _load_builtin_rules()

    _enumeration_engine = EnumerationEngine(_causal_engine)
    _risk_scorer = RiskScorer(seed=42)
    _data_loader = DataLoader(seed=42)
    _dept_aggregator = DeptAggregator(_risk_scorer)

    # 如果有数据文件，预加载数据
    if data_path and Path(data_path).exists():
        try:
            _data_loader.load_json(data_path)
        except Exception:
            pass  # 忽略加载错误


def _load_builtin_rules() -> None:
    """加载内置示例规则。"""
    builtin_rules = {
        "rules": [
            {
                "mdc_code": "J",
                "mdc_name": "呼吸系统疾病及功能障碍",
                "adrg_code": "JR1",
                "adrg_name": "呼吸系统感染",
                "drg_code": "JR11",
                "drg_name": "重度呼吸系统感染伴合并症",
                "mdc_to_adrg_condition": "*",
                "adrg_to_drg_condition": "has_diagnosis:J18.*",
            },
            {
                "mdc_code": "J",
                "mdc_name": "呼吸系统疾病及功能障碍",
                "adrg_code": "JR2",
                "adrg_name": "呼吸系统肿瘤",
                "drg_code": "JR21",
                "drg_name": "呼吸系统肿瘤伴手术",
                "mdc_to_adrg_condition": "*",
                "adrg_to_drg_condition": "has_procedure:31.* OR has_procedure:45.*",
            },
            {
                "mdc_code": "I",
                "mdc_name": "循环系统疾病及功能障碍",
                "adrg_code": "IC1",
                "adrg_name": "心血管介入手术",
                "drg_code": "IC11",
                "drg_name": "心血管介入手术伴合并症",
                "mdc_to_adrg_condition": "*",
                "adrg_to_drg_condition": "has_procedure:36.* OR has_procedure:37.*",
            },
            {
                "mdc_code": "I",
                "mdc_name": "循环系统疾病及功能障碍",
                "adrg_code": "IC2",
                "adrg_name": "心律失常",
                "drg_code": "IC21",
                "drg_name": "心律失常伴合并症",
                "mdc_to_adrg_condition": "*",
                "adrg_to_drg_condition": "age >= 18",
            },
            {
                "mdc_code": "K",
                "mdc_name": "消化系统疾病及功能障碍",
                "adrg_code": "KR1",
                "adrg_name": "消化系统手术",
                "drg_code": "KR11",
                "drg_name": "消化系统手术伴合并症",
                "mdc_to_adrg_condition": "*",
                "adrg_to_drg_condition": "has_procedure:45.* OR has_procedure:46.*",
            },
        ]
    }
    _causal_engine.load_rules_from_dict(builtin_rules)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理。"""
    _init_engines()
    global _engines_initialized
    _engines_initialized = True
    yield
    # 清理资源（如果需要）


def _ensure_engines() -> None:
    """确保引擎已初始化（懒加载）。"""
    global _engines_initialized
    if not _engines_initialized:
        _init_engines()
        _engines_initialized = True


app = FastAPI(
    title="DRG编码因果图谱API",
    description="DRG编码变更风险预测与因果图谱分析服务",
    version=__version__,
    lifespan=lifespan,
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _convert_path_to_model(path: Any) -> GroupingPathModel | None:
    """将 GroupingPath 转换为 Pydantic 模型。"""
    if path is None:
        return None
    return GroupingPathModel(
        segments=[
            {
                "from": seg.from_node.node_id,
                "to": seg.to_node.node_id,
                "condition": seg.edge.condition,
                "condition_met": seg.condition_met,
            }
            for seg in path.segments
        ],
        final_drg=path.final_drg,
        is_complete=path.is_complete,
    )


def _convert_leverage_codes(codes: list) -> list[LeverageCodeModel]:
    """将 LeverageCode 列表转换为 Pydantic 模型列表。"""
    return [
        LeverageCodeModel(
            code=lc.code,
            code_type=lc.code_type,
            change_type=lc.change_type,
            impact_score=lc.impact_score,
            description=lc.description,
        )
        for lc in codes
    ]


def _convert_path_diff(diff: Any) -> PathDiffModel | None:
    """将 PathDiff 转换为 Pydantic 模型。"""
    if diff is None:
        return None
    return PathDiffModel(
        drg_changed=diff.drg_changed,
        mdc_changed=diff.mdc_changed,
        adrg_changed=diff.adrg_changed,
        condition_changes=diff.condition_changes,
    )


def _convert_risk_result(result: Any) -> RiskScoreResultModel | None:
    """将 RiskScoreResult 转换为 Pydantic 模型。"""
    if result is None:
        return None
    return RiskScoreResultModel(
        score=result.score,
        level=result.level.value,
        leverage_codes=_convert_leverage_codes(result.leverage_codes),
        historical_prob=result.historical_prob,
        explanation=result.explanation,
        record_id=result.record_id,
        change_type=result.change_type,
        adverse_drg_change=result.adverse_drg_change,
    )


@app.get("/health", response_model=HealthResponse, tags=["健康检查"])
async def health_check():
    """健康检查端点。"""
    _ensure_engines()
    graph_summary = None
    rules_loaded = False

    if _causal_engine:
        graph_summary = _causal_engine.get_graph_summary()
        rules_loaded = _causal_engine.rules_loaded

    return HealthResponse(
        status="healthy",
        version=__version__,
        rules_loaded=rules_loaded,
        graph_summary=graph_summary,
    )


@app.post("/query", response_model=QueryResponse, tags=["查询"])
async def query_code_change(request: QueryRequest):
    """单编码对查询接口。

    检测编码变更对 DRG 分组的影响，并计算风险评分。
    """
    _ensure_engines()
    if not _enumeration_engine or not _causal_engine:
        raise HTTPException(status_code=503, detail="引擎未初始化")

    try:
        # 检测变更
        change_result = _enumeration_engine.detect_change(
            original_codes=request.original_codes,
            modified_codes=request.modified_codes,
            age=request.age,
            gender=request.gender,
        )

        # 构建响应
        response = QueryResponse(
            success=True,
            original_path=_convert_path_to_model(change_result.original_path),
            modified_path=_convert_path_to_model(change_result.modified_path),
            path_diff=_convert_path_diff(change_result.path_diff),
            leverage_codes=_convert_leverage_codes(change_result.leverage_codes),
            change_type=change_result.change_type.value,
            changed=change_result.changed,
            risk_score=None,  # 初始为空
            error=None,
        )

        # 计算风险评分
        if _risk_scorer and change_result.changed:
            from dr_g_causal.data_loader import MedicalRecord

            # 创建临时病案记录
            record = MedicalRecord(
                record_id=request.record_id or "TEMP",
                main_diagnosis=request.original_codes.split(";")[0].split(",")[0],
                age=request.age,
                gender=request.gender,
            )
            risk_result = _risk_scorer.calculate(record, change_result)
            response.risk_score = _convert_risk_result(risk_result)

        return response

    except (CausalGraphError, DataNotFoundError, InvalidInputError) as e:
        return QueryResponse(
            success=False,
            original_path=None,
            modified_path=None,
            path_diff=None,
            leverage_codes=[],
            change_type="error",
            changed=False,
            risk_score=None,
            error=str(e),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"内部错误: {str(e)}")


@app.post("/batch", response_model=BatchResponse, tags=["批量处理"])
async def batch_process(request: BatchRequest):
    """批量处理接口（同步版本）。

    批量检测多对编码变更的风险。
    """
    _ensure_engines()
    if not _enumeration_engine or not _risk_scorer:
        raise HTTPException(status_code=503, detail="引擎未初始化")

    results: list[BatchResultItem] = []
    risk_scores: list = []

    for item in request.items:
        try:
            # 检测变更
            change_result = _enumeration_engine.detect_change(
                original_codes=item.original_codes,
                modified_codes=item.modified_codes,
                age=item.age,
                gender=item.gender,
            )

            # 创建临时病案记录
            from dr_g_causal.data_loader import MedicalRecord

            record = MedicalRecord(
                record_id=item.record_id or "TEMP",
                main_diagnosis=item.original_codes.split(";")[0].split(",")[0],
                age=item.age,
                gender=item.gender,
            )

            # 计算风险评分
            risk_result = _risk_scorer.calculate(record, change_result)
            risk_scores.append(risk_result)

            results.append(BatchResultItem(
                record_id=item.record_id or f"IDX{len(results)}",
                original_codes=item.original_codes,
                modified_codes=item.modified_codes,
                risk_score=_convert_risk_result(risk_result),
                error=None,
            ))

        except Exception as e:
            results.append(BatchResultItem(
                record_id=item.record_id or f"IDX{len(results)}",
                original_codes=item.original_codes,
                modified_codes=item.modified_codes,
                risk_score=None,
                error=str(e),
            ))

    # 计算统计信息
    distribution = {"high": 0, "medium": 0, "low": 0}
    total_score = 0.0
    valid_count = 0

    for rs in risk_scores:
        if rs:
            distribution[rs.level.value] += 1
            total_score += rs.score
            valid_count += 1

    avg_score = total_score / valid_count if valid_count > 0 else 0.0

    return BatchResponse(
        success=True,
        total=len(request.items),
        processed=len(results),
        results=results,
        risk_distribution=distribution,
        average_score=round(avg_score, 2),
        cache_stats=get_cache_manager().get_stats(),
        error=None,
    )


@app.post("/batch/async", response_model=dict, tags=["批量处理"])
async def batch_process_async(request: BatchRequest):
    """异步批量处理接口。

    提交批量任务并返回 task_id，可通过 /api/batch/status/{task_id} 查询进度。
    """
    _ensure_engines()
    if not _enumeration_engine or not _risk_scorer:
        raise HTTPException(status_code=503, detail="引擎未初始化")

    # 清理过期任务
    _cleanup_expired_tasks()

    # 提交任务
    task_id = _submit_batch_task(request)

    # 在后台处理（使用 asyncio.create_task，但当前为简化实现改为同步）
    # 实际生产环境应使用后台任务队列（如 Celery）
    import asyncio
    asyncio.create_task(_process_batch_task_async(task_id, request))

    return {
        "success": True,
        "task_id": task_id,
        "message": f"批量任务已提交，共 {len(request.items)} 条记录",
        "status_url": f"/api/batch/status/{task_id}",
    }


async def _process_batch_task_async(task_id: str, request: BatchRequest) -> None:
    """异步后台处理批量任务。"""
    import asyncio
    from dr_g_causal.data_loader import MedicalRecord

    global _batch_tasks, _enumeration_engine, _risk_scorer

    task = _batch_tasks.get(task_id)
    if not task:
        return

    task["status"] = "processing"
    results: list[BatchResultItem] = []
    risk_scores: list = []

    try:
        for i, item in enumerate(request.items):
            try:
                # 检测变更
                change_result = _enumeration_engine.detect_change(
                    original_codes=item.original_codes,
                    modified_codes=item.modified_codes,
                    age=item.age,
                    gender=item.gender,
                )

                record = MedicalRecord(
                    record_id=item.record_id or f"TEMP_{i}",
                    main_diagnosis=item.original_codes.split(";")[0].split(",")[0],
                    age=item.age,
                    gender=item.gender,
                )

                risk_result = _risk_scorer.calculate(record, change_result)
                risk_scores.append(risk_result)

                results.append(BatchResultItem(
                    record_id=item.record_id or f"IDX{i}",
                    original_codes=item.original_codes,
                    modified_codes=item.modified_codes,
                    risk_score=_convert_risk_result(risk_result),
                    error=None,
                ))

            except Exception as e:
                results.append(BatchResultItem(
                    record_id=item.record_id or f"IDX{i}",
                    original_codes=item.original_codes,
                    modified_codes=item.modified_codes,
                    risk_score=None,
                    error=str(e),
                ))

            task["processed"] = i + 1
            # 每处理10条或最后一条时短暂让出控制权，以便其他请求处理
            if (i + 1) % 10 == 0 or i == len(request.items) - 1:
                await asyncio.sleep(0.01)

        distribution = {"high": 0, "medium": 0, "low": 0}
        total_score = 0.0
        valid_count = 0

        for rs in risk_scores:
            if rs:
                distribution[rs.level.value] += 1
                total_score += rs.score
                valid_count += 1

        avg_score = total_score / valid_count if valid_count > 0 else 0.0

        task["results"] = results
        task["risk_distribution"] = distribution
        task["average_score"] = round(avg_score, 2)
        task["status"] = "completed"

    except Exception as e:
        task["status"] = "failed"
        task["error"] = str(e)


@app.get("/api/batch/status/{task_id}", response_model=BatchStatusResponse, tags=["批量处理"])
async def get_batch_status(task_id: str):
    """查询批量任务状态和结果。

    通过 task_id 查询批量任务的处理进度和结果。
    """
    _cleanup_expired_tasks()

    task = _batch_tasks.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"任务 {task_id} 不存在或已过期")

    progress = (task["processed"] / task["total"] * 100) if task["total"] > 0 else 0.0

    return BatchStatusResponse(
        task_id=task_id,
        status=task["status"],
        total=task["total"],
        processed=task["processed"],
        progress=round(progress, 1),
        results=task.get("results"),
        risk_distribution=task.get("risk_distribution"),
        average_score=task.get("average_score"),
        cache_stats=get_cache_manager().get_stats(),
        error=task.get("error"),
    )


@app.get("/depts", response_model=DeptRiskResponse, tags=["看板"])
async def get_dept_risks(start_date: str | None = None, end_date: str | None = None):
    """科室风险看板数据接口。

    按科室统计高风险编码变更次数、平均风险评分等。
    支持按时间范围筛选（start_date, end_date）。
    """
    _ensure_engines()
    if not _data_loader or not _dept_aggregator:
        raise HTTPException(status_code=503, detail="引擎未初始化")

    # 加载数据
    records = []
    data_path = _get_default_data_path()
    if data_path and Path(data_path).exists():
        try:
            records = _data_loader.load_json(data_path)
        except Exception:
            pass

    # 如果没有数据，返回空结果
    if not records:
        return DeptRiskResponse(
            success=True,
            depts=[],
            total_cases=0,
            overall_distribution={"high": 0, "medium": 0, "low": 0},
            error=None,
        )

    # 使用 DeptAggregator 进行聚合
    dept_summaries = _dept_aggregator.aggregate_by_dept(records, start_date, end_date)

    # 构建响应
    dept_items = []
    total_high = 0
    total_medium = 0
    total_low = 0

    for dept, summary in sorted(dept_summaries.items()):
        dept_items.append(DeptRiskItem(
            dept=summary.dept,
            total_cases=summary.total_cases,
            high_risk_count=summary.high_risk_count,
            medium_risk_count=summary.medium_risk_count,
            low_risk_count=summary.low_risk_count,
            average_score=round(summary.average_score, 2),
            high_risk_codes=summary.high_risk_codes[:10],
        ))
        total_high += summary.high_risk_count
        total_medium += summary.medium_risk_count
        total_low += summary.low_risk_count

    return DeptRiskResponse(
        success=True,
        depts=dept_items,
        total_cases=len(records),
        overall_distribution={
            "high": total_high,
            "medium": total_medium,
            "low": total_low,
        },
        error=None,
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理器。"""
    error_message = str(exc)

    # 根据异常类型确定错误代码
    if isinstance(exc, InvalidInputError):
        return _make_error_response(
            error=error_message,
            code="INVALID_INPUT",
            details={"type": "InvalidInputError"},
            status_code=400,
        )
    elif isinstance(exc, InvalidCodeError):
        return _make_error_response(
            error=error_message,
            code="INVALID_CODE",
            details={"type": "InvalidCodeError"},
            status_code=400,
        )
    elif isinstance(exc, DataNotFoundError):
        return _make_error_response(
            error=error_message,
            code="DATA_NOT_FOUND",
            details={"type": "DataNotFoundError"},
            status_code=404,
        )
    elif isinstance(exc, NetworkError):
        return _make_error_response(
            error=error_message,
            code="NETWORK_ERROR",
            details={"type": "NetworkError"},
            status_code=503,
        )
    elif isinstance(exc, CausalGraphError):
        return _make_error_response(
            error=error_message,
            code="CAUSAL_GRAPH_ERROR",
            details={"type": "CausalGraphError"},
            status_code=500,
        )
    else:
        return _make_error_response(
            error=error_message,
            code="INTERNAL_ERROR",
            details={"type": type(exc).__name__},
            status_code=500,
        )


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
