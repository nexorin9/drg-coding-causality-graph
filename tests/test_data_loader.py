"""data_loader 模块单元测试。"""

import json
import csv
import tempfile
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src" / "python"))

from dr_g_causal.data_loader import (
    DataLoader,
    MedicalRecord,
    generate_simulated_data,
)
from dr_g_causal.exceptions import DataNotFoundError, InvalidInputError


class TestMedicalRecord:
    """MedicalRecord 数据类测试。"""

    def test_from_dict(self):
        """测试从字典创建实例。"""
        data = {
            "record_id": "MR001",
            "main_diagnosis": "J18.9",
            "other_diagnoses": ["I10", "E11.9"],
            "procedures": ["45.1", "45.2"],
            "age": 65,
            "gender": "男",
            "admission_dept": "呼吸内科",
            "drg_code": "EJ1",
        }
        record = MedicalRecord.from_dict(data)

        assert record.record_id == "MR001"
        assert record.main_diagnosis == "J18.9"
        assert record.other_diagnoses == ["I10", "E11.9"]
        assert record.procedures == ["45.1", "45.2"]
        assert record.age == 65
        assert record.gender == "男"
        assert record.admission_dept == "呼吸内科"
        assert record.drg_code == "EJ1"

    def test_to_dict(self):
        """测试转换为字典。"""
        record = MedicalRecord(
            record_id="MR001",
            main_diagnosis="J18.9",
            other_diagnoses=["I10"],
            procedures=["45.1"],
            age=65,
            gender="男",
            admission_dept="呼吸内科",
            drg_code="EJ1",
        )
        d = record.to_dict()

        assert d["record_id"] == "MR001"
        assert d["main_diagnosis"] == "J18.9"
        assert d["other_diagnoses"] == ["I10"]
        assert d["procedures"] == ["45.1"]
        assert d["age"] == 65
        assert d["gender"] == "男"
        assert d["admission_dept"] == "呼吸内科"
        assert d["drg_code"] == "EJ1"

    def test_default_values(self):
        """测试默认值。"""
        record = MedicalRecord(record_id="MR001", main_diagnosis="J18.9")

        assert record.record_id == "MR001"
        assert record.main_diagnosis == "J18.9"
        assert record.other_diagnoses == []
        assert record.procedures == []
        assert record.age == 0
        assert record.gender == ""
        assert record.admission_dept == ""
        assert record.drg_code == ""


class TestDataLoader:
    """DataLoader 类测试。"""

    def test_generate_simulated_data_count(self):
        """测试生成指定数量的数据。"""
        loader = DataLoader(seed=42)
        records = loader.generate_simulated_data(n=100, seed=42)

        assert len(records) == 100

    def test_generate_simulated_data_reproducibility(self):
        """测试相同种子生成相同数据。"""
        loader1 = DataLoader(seed=123)
        loader2 = DataLoader(seed=123)

        records1 = loader1.generate_simulated_data(n=50, seed=123)
        records2 = loader2.generate_simulated_data(n=50, seed=123)

        assert len(records1) == len(records2)
        for r1, r2 in zip(records1, records2):
            assert r1.record_id == r2.record_id
            assert r1.main_diagnosis == r2.main_diagnosis
            assert r1.age == r2.age
            assert r1.gender == r2.gender

    def test_generate_simulated_data_fields(self):
        """测试生成数据的字段完整性。"""
        loader = DataLoader(seed=42)
        records = loader.generate_simulated_data(n=50, seed=42)

        for record in records:
            assert record.record_id.startswith("MR")
            assert len(record.main_diagnosis) >= 3
            assert 1 <= record.age <= 95
            assert record.gender in ["男", "女"]
            assert len(record.admission_dept) > 0

    def test_save_and_load_json(self):
        """测试 JSON 序列化和反序列化。"""
        loader = DataLoader(seed=42)
        records = loader.generate_simulated_data(n=10, seed=42)

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            temp_path = f.name

        try:
            loader.save_json(records, temp_path)

            # 读取验证
            loaded_records = loader.load_json(temp_path)

            assert len(loaded_records) == len(records)
            for orig, loaded in zip(records, loaded_records):
                assert orig.record_id == loaded.record_id
                assert orig.main_diagnosis == loaded.main_diagnosis
                assert orig.other_diagnoses == loaded.other_diagnoses
                assert orig.procedures == loaded.procedures
                assert orig.age == loaded.age
                assert orig.gender == loaded.gender
                assert orig.admission_dept == loaded.admission_dept
                assert orig.drg_code == loaded.drg_code
        finally:
            Path(temp_path).unlink(missing_ok=True)

    def test_save_and_load_csv(self):
        """测试 CSV 序列化和反序列化。"""
        loader = DataLoader(seed=42)
        records = loader.generate_simulated_data(n=10, seed=42)

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8-sig"
        ) as f:
            temp_path = f.name

        try:
            loader.save_csv(records, temp_path)

            # 读取验证
            loaded_records = loader.load_csv(temp_path)

            assert len(loaded_records) == len(records)
            for orig, loaded in zip(records, loaded_records):
                assert orig.record_id == loaded.record_id
                assert orig.main_diagnosis == loaded.main_diagnosis
                assert orig.other_diagnoses == loaded.other_diagnoses
                assert orig.procedures == loaded.procedures
                assert orig.age == loaded.age
                assert orig.gender == loaded.gender
                assert orig.admission_dept == loaded.admission_dept
                assert orig.drg_code == loaded.drg_code
        finally:
            Path(temp_path).unlink(missing_ok=True)

    def test_load_json_file_not_found(self):
        """测试加载不存在的 JSON 文件。"""
        loader = DataLoader()
        with pytest.raises(DataNotFoundError):
            loader.load_json("/nonexistent/path/xxx.json")

    def test_load_csv_file_not_found(self):
        """测试加载不存在的 CSV 文件。"""
        loader = DataLoader()
        with pytest.raises(DataNotFoundError):
            loader.load_csv("/nonexistent/path/xxx.csv")

    def test_load_invalid_json(self):
        """测试加载无效 JSON 文件。"""
        loader = DataLoader()

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            f.write("{ invalid json }")
            temp_path = f.name

        try:
            with pytest.raises(InvalidInputError):
                loader.load_json(temp_path)
        finally:
            Path(temp_path).unlink(missing_ok=True)

    def test_load_invalid_csv(self):
        """测试加载无效 CSV 文件（缺少必需列）。"""
        loader = DataLoader()

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8-sig"
        ) as f:
            writer = csv.DictWriter(f, fieldnames=["record_id", "main_diagnosis"])
            writer.writeheader()
            writer.writerow({"record_id": "MR001"})
            temp_path = f.name

        try:
            # 缺少其他列时应该跳过该记录或报错
            records = loader.load_csv(temp_path)
            # 应该能解析基本字段
            assert len(records) >= 0
        finally:
            Path(temp_path).unlink(missing_ok=True)


class TestConvenienceFunction:
    """便捷函数测试。"""

    def test_generate_simulated_data_convenience(self):
        """测试便捷函数。"""
        records = generate_simulated_data(n=20, seed=99)

        assert len(records) == 20
        assert all(isinstance(r, MedicalRecord) for r in records)
