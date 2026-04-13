"""模拟病案首页数据读取模块。

支持：
- 从 JSON/CSV 文件读取真实或模拟数据
- 生成模拟病案首页数据
- 导出数据为 JSON/CSV 格式
"""

import csv
import json
import random
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from dr_g_causal.exceptions import DataNotFoundError, InvalidInputError


# 常见主要诊断编码池（模拟真实分布）
MAIN_DIAGNOSIS_CODES = [
    "J18.9", "I10", "E11.9", "K29.5", "N39.0", "J44.1", "I25.1", "M54.5",
    "K30", "R10.9", "R50.9", "R51", "R05", "R21", "J20.9", "J40",
    "I48.0", "I50.0", "I63.9", "I21.0", "I21.4", "J45.9", "J42",
    "E10.9", "E11.9", "E14.9", "E78.5", "E66.0", "E03.9", "E05.9",
    "K21.0", "K25.0", "K26.0", "K57.9", "K59.0", "K70.3", "K76.0",
    "N17.9", "N18.3", "N20.0", "N40.0", "N80.0", "N83.0", "N83.5",
    "M06.9", "M10.9", "M17.9", "M19.9", "M47.8", "M79.1", "M79.3",
    "G40.9", "G43.9", "G47.0", "G54.1", "H10.9", "H25.0", "H26.9",
    "J00", "J02.9", "J03.9", "J06.9", "J09.9", "J12.8", "J15.9",
    "L03.9", "L08.9", "L20.9", "L50.9", "L70.0",
    "O80", "O26.9", "O14.9", "O36.9", "O60", "O69.0",
    "A09.0", "B34.9", "B18.2", "B24.0",
    "R00.0", "R00.1", "R00.2", "R07.3", "R07.4", "R10.1", "R10.3",
    "R11.2", "R17", "R18", "R19.0", "R19.7", "R25.2", "R26.0",
    "Z00.0", "Z23", "Z51.0", "Z51.1", "Z96.1", "Z96.6",
]

# 其他诊断编码池（更多样化）
OTHER_DIAGNOSIS_CODES = [
    "I10", "E11.9", "K29.5", "N39.0", "J18.9", "I25.1", "M54.5",
    "E78.5", "E66.0", "I48.0", "I50.0", "N18.3", "N20.0",
    "K21.0", "K70.3", "K76.0", "J45.9", "J44.1", "E10.9",
    "M06.9", "M10.9", "M79.1", "G40.9", "G47.0", "H10.9",
    "Z96.1", "Z96.6", "Z87.4", "Z82.4", "Z83.4", "Z91.1",
    "R03.0", "R07.2", "R07.4", "R10.1", "R10.3", "R11.2",
    "D64.9", "D50.9", "D69.6", "D57.1",
    "F17.9", "F32.9", "F41.1", "F41.9", "F43.1", "F43.2",
    "O99.0", "O99.3", "O99.4", "O99.5",
]

# 手术操作编码池
PROCEDURE_CODES = [
    "31.1", "31.2", "31.4", "31.5", "31.6", "31.7", "31.8", "31.9",
    "45.1", "45.2", "45.3", "45.4", "45.5", "45.6", "45.7", "45.8",
    "51.0", "51.1", "51.2", "51.3", "51.4", "51.5", "51.6", "51.7",
    "47.0", "47.1", "47.2", "47.9", "48.0", "48.1", "48.6", "48.7",
    "38.0", "38.1", "38.2", "38.3", "38.4", "38.5", "38.6", "38.7",
    "39.0", "39.1", "39.2", "39.3", "39.4", "39.5", "39.6", "39.7",
    "86.0", "86.1", "86.2", "86.3", "86.4", "86.5", "86.6", "86.7",
    "00.0", "00.1", "00.2", "00.3", "00.4", "00.5", "00.6", "00.7",
    "01.0", "01.1", "01.2", "01.3", "01.4", "01.5", "01.6",
    "02.0", "02.1", "02.2", "02.3", "02.4", "02.5", "02.6",
    "03.0", "03.1", "03.2", "03.3", "03.4", "03.5", "03.6",
    "04.0", "04.1", "04.2", "04.3", "04.4", "04.5", "04.6",
    "99.0", "99.1", "99.2", "99.3", "99.4", "99.5", "99.6", "99.7",
    "96.0", "96.1", "96.2", "96.3", "96.4", "96.5", "96.6",
]

# 科室列表
DEPARTMENTS = [
    "呼吸内科", "心血管内科", "消化内科", "内分泌科", "肾脏内科",
    "神经内科", "血液科", "风湿免疫科", "感染科", "急诊科",
    "普通外科", "骨科", "神经外科", "泌尿外科", "胸外科",
    "烧伤科", "妇科", "产科", "儿科", "新生儿科",
    "眼科", "耳鼻喉科", "口腔科", "皮肤科", "肿瘤科",
    "康复医学科", "麻醉科", "重症医学科", "放射科", "超声科",
]

# 性别枚举
GENDERS = ["男", "女"]

# DRG编码池（模拟）
DRG_CODES = [
    "AA1", "AB1", "AC1", "AD1", "AE1",
    "BA1", "BB1", "BC1", "BD1", "BE1",
    "CA1", "CB1", "CC1", "CD1", "CE1",
    "DA1", "DB1", "DC1", "DD1", "DE1",
    "EA1", "EB1", "EC1", "ED1", "EE1",
    "FA1", "FB1", "FC1", "FD1", "FE1",
]


@dataclass
class MedicalRecord:
    """病案首页数据类。

    Attributes:
        record_id: 病案号（唯一标识）
        main_diagnosis: 主要诊断编码（ICD-10）
        other_diagnoses: 其他诊断编码列表（ICD-10）
        procedures: 手术操作编码列表（ICD-9-CM）
        age: 年龄
        gender: 性别
        admission_dept: 入院科室
        drg_code: DRG分组编码（如果有）
    """
    record_id: str
    main_diagnosis: str
    other_diagnoses: list[str] = field(default_factory=list)
    procedures: list[str] = field(default_factory=list)
    age: int = 0
    gender: str = ""
    admission_dept: str = ""
    drg_code: str = ""

    def to_dict(self) -> dict[str, Any]:
        """转换为字典格式。"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MedicalRecord":
        """从字典创建实例。"""
        return cls(
            record_id=data.get("record_id", ""),
            main_diagnosis=data.get("main_diagnosis", ""),
            other_diagnoses=data.get("other_diagnoses", []),
            procedures=data.get("procedures", []),
            age=data.get("age", 0),
            gender=data.get("gender", ""),
            admission_dept=data.get("admission_dept", ""),
            drg_code=data.get("drg_code", ""),
        )


class DataLoader:
    """病案数据加载器。

    支持从 JSON/CSV 文件加载数据，或生成模拟数据。
    """

    def __init__(self, seed: int | None = None):
        """初始化数据加载器。

        Args:
            seed: 随机种子，用于模拟数据生成。如果为 None，则使用系统时间。
        """
        self.seed = seed
        if seed is not None:
            random.seed(seed)

    def load_json(self, path: str | Path) -> list[MedicalRecord]:
        """从 JSON 文件加载病案数据。

        Args:
            path: JSON 文件路径

        Returns:
            MedicalRecord 列表

        Raises:
            DataNotFoundError: 文件不存在或无法读取
            InvalidInputError: JSON 格式错误
        """
        path = Path(path)
        if not path.exists():
            raise DataNotFoundError(f"文件不存在: {path}")

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise InvalidInputError(f"JSON 格式错误: {e}")

        if not isinstance(data, list):
            raise InvalidInputError("JSON 文件根节点必须是数组")

        records = []
        for item in data:
            try:
                records.append(MedicalRecord.from_dict(item))
            except Exception:
                # 跳过格式错误的记录
                continue

        return records

    def load_csv(self, path: str | Path) -> list[MedicalRecord]:
        """从 CSV 文件加载病案数据。

        CSV 文件应包含以下列：
        - record_id: 病案号
        - main_diagnosis: 主要诊断
        - other_diagnoses: 其他诊断（多个用分号分隔）
        - procedures: 手术操作（多个用分号分隔）
        - age: 年龄
        - gender: 性别
        - admission_dept: 入院科室
        - drg_code: DRG编码

        Args:
            path: CSV 文件路径

        Returns:
            MedicalRecord 列表

        Raises:
            DataNotFoundError: 文件不存在或无法读取
            InvalidInputError: CSV 格式错误
        """
        path = Path(path)
        if not path.exists():
            raise DataNotFoundError(f"文件不存在: {path}")

        records = []
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    # 解析分号分隔的列表字段
                    other_diagnoses = []
                    if row.get("other_diagnoses"):
                        other_diagnoses = [
                            d.strip() for d in row["other_diagnoses"].split(";") if d.strip()
                        ]

                    procedures = []
                    if row.get("procedures"):
                        procedures = [
                            p.strip() for p in row["procedures"].split(";") if p.strip()
                        ]

                    try:
                        records.append(MedicalRecord(
                            record_id=row.get("record_id", ""),
                            main_diagnosis=row.get("main_diagnosis", ""),
                            other_diagnoses=other_diagnoses,
                            procedures=procedures,
                            age=int(row.get("age", 0)) if row.get("age") else 0,
                            gender=row.get("gender", ""),
                            admission_dept=row.get("admission_dept", ""),
                            drg_code=row.get("drg_code", ""),
                        ))
                    except (ValueError, TypeError):
                        # 跳过格式错误的记录
                        continue
        except csv.Error as e:
            raise InvalidInputError(f"CSV 格式错误: {e}")

        return records

    def save_json(self, records: list[MedicalRecord], path: str | Path) -> None:
        """导出病案数据为 JSON 文件。

        Args:
            records: MedicalRecord 列表
            path: 输出文件路径
        """
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        data = [r.to_dict() for r in records]
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def save_csv(self, records: list[MedicalRecord], path: str | Path) -> None:
        """导出病案数据为 CSV 文件。

        Args:
            records: MedicalRecord 列表
            path: 输出文件路径
        """
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            fieldnames = [
                "record_id", "main_diagnosis", "other_diagnoses",
                "procedures", "age", "gender", "admission_dept", "drg_code"
            ]
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()

            for record in records:
                writer.writerow({
                    "record_id": record.record_id,
                    "main_diagnosis": record.main_diagnosis,
                    "other_diagnoses": ";".join(record.other_diagnoses),
                    "procedures": ";".join(record.procedures),
                    "age": record.age,
                    "gender": record.gender,
                    "admission_dept": record.admission_dept,
                    "drg_code": record.drg_code,
                })

    def generate_simulated_data(
        self,
        n: int = 1000,
        seed: int | None = None,
    ) -> list[MedicalRecord]:
        """生成模拟病案首页数据。

        Args:
            n: 生成记录数量
            seed: 随机种子

        Returns:
            MedicalRecord 列表
        """
        if seed is not None:
            random.seed(seed)

        records = []
        for i in range(n):
            # 生成病案号
            record_id = f"MR{20240001 + i:08d}"

            # 随机选择主要诊断
            main_diagnosis = random.choice(MAIN_DIAGNOSIS_CODES)

            # 随机选择 0-5 个其他诊断
            num_other = random.randint(0, 5)
            other_diagnoses = random.sample(OTHER_DIAGNOSIS_CODES, min(num_other, len(OTHER_DIAGNOSIS_CODES)))

            # 随机选择 0-3 个手术操作（约30%无手术）
            num_procedures = random.choices(
                [0, 1, 2, 3],
                weights=[30, 35, 25, 10],
            )[0]
            procedures = random.sample(PROCEDURE_CODES, min(num_procedures, len(PROCEDURE_CODES)))

            # 随机年龄（1-95岁，正态分布中间集中）
            age = int(random.gauss(55, 20))
            age = max(1, min(95, age))

            # 随机性别
            gender = random.choice(GENDERS)

            # 随机科室
            admission_dept = random.choice(DEPARTMENTS)

            # 模拟 DRG 编码（基于主要诊断简单映射）
            mdc_letter = main_diagnosis[0]
            drg_code = f"{mdc_letter}{random.randint(1, 9):d}{random.randint(1, 9):d}"

            records.append(MedicalRecord(
                record_id=record_id,
                main_diagnosis=main_diagnosis,
                other_diagnoses=other_diagnoses,
                procedures=procedures,
                age=age,
                gender=gender,
                admission_dept=admission_dept,
                drg_code=drg_code,
            ))

        # 恢复原始随机状态
        if seed is not None:
            random.seed()

        return records


def generate_simulated_data(n: int = 1000, seed: int | None = None) -> list[MedicalRecord]:
    """生成模拟病案首页数据（便捷函数）。

    Args:
        n: 生成记录数量
        seed: 随机种子

    Returns:
        MedicalRecord 列表
    """
    return DataLoader(seed=seed).generate_simulated_data(n=n, seed=seed)
