"""API 集成测试。"""

import pytest
from fastapi.testclient import TestClient
import sys
from pathlib import Path

# 添加 src/python 到路径
src_python = Path(__file__).parent.parent / "src" / "python"
sys.path.insert(0, str(src_python))

from api_server import app


@pytest.fixture
def client():
    """创建测试客户端。"""
    return TestClient(app)


def test_health_check(client):
    """测试健康检查端点。"""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data
    assert "rules_loaded" in data


def test_query_endpoint(client):
    """测试单编码对查询接口。"""
    response = client.post("/query", json={
        "original_codes": "J18.9;I10",
        "modified_codes": "J18.8;I10",
        "age": 65,
        "gender": "男",
        "record_id": "TEST001"
    })
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "original_path" in data
    assert "modified_path" in data
    assert "leverage_codes" in data
    assert "risk_score" in data


def test_query_with_no_change(client):
    """测试无变更的查询。"""
    response = client.post("/query", json={
        "original_codes": "J18.9;I10",
        "modified_codes": "J18.9;I10",
        "age": 65,
        "gender": "男",
        "record_id": "TEST002"
    })
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["changed"] is False


def test_batch_endpoint(client):
    """测试批量处理接口。"""
    response = client.post("/batch", json={
        "items": [
            {
                "original_codes": "J18.9;I10",
                "modified_codes": "J18.8;I10",
                "age": 65,
                "gender": "男",
                "record_id": "BATCH001"
            },
            {
                "original_codes": "I10;31.1",
                "modified_codes": "I10;31.2",
                "age": 70,
                "gender": "女",
                "record_id": "BATCH002"
            }
        ]
    })
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["total"] == 2
    assert data["processed"] == 2
    assert len(data["results"]) == 2
    assert "risk_distribution" in data
    assert "average_score" in data


def test_depts_endpoint(client):
    """测试科室风险看板接口。"""
    response = client.get("/depts")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "depts" in data
    assert "total_cases" in data
    assert "overall_distribution" in data


def test_query_invalid_codes(client):
    """测试无效编码的处理。"""
    response = client.post("/query", json={
        "original_codes": "",
        "modified_codes": "",
        "age": 0,
        "gender": "",
        "record_id": "TEST003"
    })
    # 即使编码为空，也应该返回 200（错误在业务逻辑层处理）
    assert response.status_code == 200
    data = response.json()
    # success 可能为 False，但请求本身是有效的
    assert "success" in data
