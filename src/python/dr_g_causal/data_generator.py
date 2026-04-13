"""示例数据生成脚本。

生成 DRG 编码因果图谱系统的示例数据：
- sample_records.json: 1000+ 条模拟病案首页数据
- sample_changes.json: 10+ 个编码变更示例（高/中/低风险）

用法:
    python -m dr_g_causal.data_generator [--regenerate]
"""

import argparse
import json
import random
import sys
from datetime import datetime
from pathlib import Path

# 添加父目录到路径，以便导入 dr_g_causal
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from dr_g_causal.data_loader import (
    DataLoader,
    MedicalRecord,
    MAIN_DIAGNOSIS_CODES,
    OTHER_DIAGNOSIS_CODES,
    PROCEDURE_CODES,
    DEPARTMENTS,
    GENDERS,
)


# ========================
# 示例编码变更定义
# ========================

SAMPLE_CHANGES = [
    # 高风险变更：主要诊断跨MDC变更
    {
        "change_id": "CHG001",
        "description": "主要诊断从肺炎(J18.9)变更为心脏病(I25.1)，跨MDC",
        "risk_level": "HIGH",
        "original": {
            "main_diagnosis": "J18.9",
            "other_diagnoses": ["I10", "E11.9"],
            "procedures": []
        },
        "modified": {
            "main_diagnosis": "I25.1",
            "other_diagnoses": ["I10", "E11.9"],
            "procedures": []
        },
        "expected_drg_change": "从呼吸系统MDC(E)切换到循环系统MDC(F)",
        "leverage_codes": ["main_diagnosis:J18.9→I25.1"]
    },
    # 高风险变更：主要诊断变更导致ADRG切换
    {
        "change_id": "CHG002",
        "description": "主要诊断从糖尿病伴并发症(E11.9)变更为糖尿病不伴并发症相关诊断",
        "risk_level": "HIGH",
        "original": {
            "main_diagnosis": "E11.9",
            "other_diagnoses": ["I10"],
            "procedures": []
        },
        "modified": {
            "main_diagnosis": "E14.9",
            "other_diagnoses": ["I10"],
            "procedures": []
        },
        "expected_drg_change": "JJ21→JJ22，权重从1.0降至0.7",
        "leverage_codes": ["main_diagnosis:E11.9→E14.9"]
    },
    # 高风险变更：手术操作变更导致ADRG核心手术变化
    {
        "change_id": "CHG003",
        "description": "心血管手术从冠脉支架(36.1)变更为单纯造影(36.0)",
        "risk_level": "HIGH",
        "original": {
            "main_diagnosis": "I25.1",
            "other_diagnoses": ["I10"],
            "procedures": ["36.1"]
        },
        "modified": {
            "main_diagnosis": "I25.1",
            "other_diagnoses": ["I10"],
            "procedures": ["36.0"]
        },
        "expected_drg_change": "FJ11→FJ12，权重从3.0降至2.5",
        "leverage_codes": ["procedure:36.1→36.0"]
    },
    # 中风险变更：增加关键手术操作
    {
        "change_id": "CHG004",
        "description": "呼吸系统手术增加气管切开(31.1)，触发手术分组规则",
        "risk_level": "MEDIUM",
        "original": {
            "main_diagnosis": "J18.9",
            "other_diagnoses": ["J44.1"],
            "procedures": []
        },
        "modified": {
            "main_diagnosis": "J18.9",
            "other_diagnoses": ["J44.1"],
            "procedures": ["31.1"]
        },
        "expected_drg_change": "可能从EJ1外科组转至EJ1其他手术，权重变化",
        "leverage_codes": ["procedure:增加31.1"]
    },
    # 中风险变更：其他诊断影响分组
    {
        "change_id": "CHG005",
        "description": "消化系统病例增加并发症K21.0(胃食管反流)作为其他诊断",
        "risk_level": "MEDIUM",
        "original": {
            "main_diagnosis": "K70.3",
            "other_diagnoses": [],
            "procedures": []
        },
        "modified": {
            "main_diagnosis": "K70.3",
            "other_diagnoses": ["K21.0"],
            "procedures": []
        },
        "expected_drg_change": "其他诊断可能影响ADRG确定",
        "leverage_codes": ["other_diagnosis:增加K21.0"]
    },
    # 中风险变更：手术操作替换
    {
        "change_id": "CHG006",
        "description": "泌尿系统手术从碎石(55.1)变更为其他泌尿手术(55.2)",
        "risk_level": "MEDIUM",
        "original": {
            "main_diagnosis": "N20.0",
            "other_diagnoses": ["N39.0"],
            "procedures": ["55.1"]
        },
        "modified": {
            "main_diagnosis": "N20.0",
            "other_diagnoses": ["N39.0"],
            "procedures": ["55.2"]
        },
        "expected_drg_change": "可能影响DRG细分组",
        "leverage_codes": ["procedure:55.1→55.2"]
    },
    # 低风险变更：同组内编码微调
    {
        "change_id": "CHG007",
        "description": "主要诊断从J18.9变更为J18.8（同一亚组）",
        "risk_level": "LOW",
        "original": {
            "main_diagnosis": "J18.9",
            "other_diagnoses": [],
            "procedures": []
        },
        "modified": {
            "main_diagnosis": "J18.8",
            "other_diagnoses": [],
            "procedures": []
        },
        "expected_drg_change": "仍在同一DRG分组，权重不变",
        "leverage_codes": []
    },
    # 低风险变更：其他诊断顺序调整
    {
        "change_id": "CHG008",
        "description": "其他诊断列表顺序调整，不改变诊断集合本身",
        "risk_level": "LOW",
        "original": {
            "main_diagnosis": "I10",
            "other_diagnoses": ["E11.9", "K29.5", "N39.0"],
            "procedures": []
        },
        "modified": {
            "main_diagnosis": "I10",
            "other_diagnoses": ["K29.5", "E11.9", "N39.0"],
            "procedures": []
        },
        "expected_drg_change": "DRG分组不变",
        "leverage_codes": []
    },
    # 低风险变更：新生儿年龄精准化
    {
        "change_id": "CHG009",
        "description": "新生儿病例年龄从0岁精确到具体天数(出生后7天 vs 28天内新生儿)",
        "risk_level": "LOW",
        "original": {
            "main_diagnosis": "P59.9",
            "other_diagnoses": [],
            "procedures": []
        },
        "modified": {
            "main_diagnosis": "P59.9",
            "other_diagnoses": [],
            "procedures": []
        },
        "expected_drg_change": "年龄字段变化不影响编码，但可能影响特定DRG规则判断",
        "leverage_codes": ["age字段"]
    },
    # 低风险变更：无手术变更有无手术
    {
        "change_id": "CHG010",
        "description": "消化系统病例增加非关键操作(45.4胃肠检查)",
        "risk_level": "LOW",
        "original": {
            "main_diagnosis": "K29.5",
            "other_diagnoses": [],
            "procedures": []
        },
        "modified": {
            "main_diagnosis": "K29.5",
            "other_diagnoses": [],
            "procedures": ["45.4"]
        },
        "expected_drg_change": "GJ2保守治疗组，可能因检查操作而有轻微权重变化",
        "leverage_codes": ["procedure:增加45.4"]
    },
    # 中风险变更：多诊断联动
    {
        "change_id": "CHG011",
        "description": "糖尿病病例主要诊断不变，但增加心血管并发症作为其他诊断",
        "risk_level": "MEDIUM",
        "original": {
            "main_diagnosis": "E11.9",
            "other_diagnoses": [],
            "procedures": []
        },
        "modified": {
            "main_diagnosis": "E11.9",
            "other_diagnoses": ["I25.1", "I10"],
            "procedures": []
        },
        "expected_drg_change": "JJ21组内可能因并发症增加产生费用差异",
        "leverage_codes": ["other_diagnosis:增加I25.1,I10"]
    },
    # 高风险变更：手术操作完全替换
    {
        "change_id": "CHG012",
        "description": "骨科手术从开放复位(79.0)变更为闭合复位(79.1)，严重影响DRG",
        "risk_level": "HIGH",
        "original": {
            "main_diagnosis": "M84.4",
            "other_diagnoses": [],
            "procedures": ["79.0"]
        },
        "modified": {
            "main_diagnosis": "M84.4",
            "other_diagnoses": [],
            "procedures": ["79.1"]
        },
        "expected_drg_change": "IJ11→IJ12，权重从2.2降至1.8",
        "leverage_codes": ["procedure:79.0→79.1"]
    },
]


def generate_sample_records(n: int = 1000, seed: int = 42) -> list[dict]:
    """生成模拟病案首页数据。

    Args:
        n: 记录数量
        seed: 随机种子

    Returns:
        字典列表
    """
    random.seed(seed)
    records = []

    for i in range(n):
        record_id = f"MR{20240001 + i:08d}"

        # 主要诊断
        main_diagnosis = random.choice(MAIN_DIAGNOSIS_CODES)

        # 其他诊断（0-5个）
        num_other = random.randint(0, 5)
        other_diagnoses = random.sample(
            OTHER_DIAGNOSIS_CODES,
            min(num_other, len(OTHER_DIAGNOSIS_CODES))
        )

        # 手术操作（约30%无手术）
        num_procedures = random.choices(
            [0, 1, 2, 3],
            weights=[30, 35, 25, 10],
        )[0]
        procedures = random.sample(
            PROCEDURE_CODES,
            min(num_procedures, len(PROCEDURE_CODES))
        )

        # 年龄（1-95岁，正态分布）
        age = int(random.gauss(55, 20))
        age = max(1, min(95, age))

        # 性别
        gender = random.choice(GENDERS)

        # 科室
        admission_dept = random.choice(DEPARTMENTS)

        # 模拟DRG编码（基于主要诊断首字母简单映射）
        mdc_letter = main_diagnosis[0]
        drg_code = f"{mdc_letter}{random.randint(1, 9):d}{random.randint(1, 9):d}"

        records.append({
            "record_id": record_id,
            "main_diagnosis": main_diagnosis,
            "other_diagnoses": other_diagnoses,
            "procedures": procedures,
            "age": age,
            "gender": gender,
            "admission_dept": admission_dept,
            "drg_code": drg_code,
        })

    return records


def generate_sample_changes() -> list[dict]:
    """返回预定义的编码变更示例。

    Returns:
        变更字典列表
    """
    return SAMPLE_CHANGES


def main():
    parser = argparse.ArgumentParser(
        description="生成 DRG 编码因果图谱系统示例数据"
    )
    parser.add_argument(
        "--regenerate",
        action="store_true",
        help="强制重新生成所有数据文件"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="随机种子（默认: 42）"
    )
    args = parser.parse_args()

    # 获取 data 目录路径（从 src/python/dr_g_causal/data_generator.py 向上4层到项目根目录）
    data_dir = Path(__file__).parent.parent.parent.parent / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    records_path = data_dir / "sample_records.json"
    changes_path = data_dir / "sample_changes.json"

    # 生成/更新 sample_records.json
    if args.regenerate or not records_path.exists():
        print(f"生成 sample_records.json ({args.seed} 种子)...")
        records = generate_sample_records(n=1000, seed=args.seed)
        with open(records_path, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        print(f"  已写入 {records_path} ({len(records)} 条记录)")
    else:
        print(f"sample_records.json 已存在，使用现有文件")
        with open(records_path, encoding="utf-8") as f:
            records = json.load(f)
        print(f"  现有 {len(records)} 条记录")

    # 生成 sample_changes.json
    print(f"生成 sample_changes.json...")
    changes = generate_sample_changes()
    with open(changes_path, "w", encoding="utf-8") as f:
        json.dump(changes, f, ensure_ascii=False, indent=2)
    print(f"  已写入 {changes_path} ({len(changes)} 条变更示例)")

    # 验证数据
    print("\n验证数据文件...")
    try:
        loader = DataLoader()
        loaded_records = loader.load_json(records_path)
        print(f"  sample_records.json: OK ({len(loaded_records)} 条记录)")

        with open(changes_path, encoding="utf-8") as f:
            loaded_changes = json.load(f)
        print(f"  sample_changes.json: OK ({len(loaded_changes)} 条变更示例)")

        # 统计风险级别
        high = sum(1 for c in loaded_changes if c["risk_level"] == "HIGH")
        medium = sum(1 for c in loaded_changes if c["risk_level"] == "MEDIUM")
        low = sum(1 for c in loaded_changes if c["risk_level"] == "LOW")
        print(f"  风险分布: 高危={high}, 中危={medium}, 低危={low}")

    except Exception as e:
        print(f"  验证失败: {e}")
        return 1

    print("\n数据生成完成!")
    return 0


if __name__ == "__main__":
    sys.exit(main())