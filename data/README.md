# 示例数据说明

本目录包含 DRG 编码因果图谱系统的示例数据文件。

## 文件列表

### sample_records.json

模拟病案首页数据（1000 条记录）。

**字段说明：**

| 字段 | 类型 | 说明 |
|------|------|------|
| `record_id` | string | 病案号，格式：MR+8位数字 |
| `main_diagnosis` | string | 主要诊断编码（ICD-10） |
| `other_diagnoses` | array[string] | 其他诊断编码列表（ICD-10） |
| `procedures` | array[string] | 手术操作编码列表（ICD-9-CM） |
| `age` | int | 患者年龄（1-95岁） |
| `gender` | string | 性别（男/女） |
| `admission_dept` | string | 入院科室 |
| `drg_code` | string | DRG分组编码 |

**示例：**

```json
{
  "record_id": "MR20240001",
  "main_diagnosis": "J18.9",
  "other_diagnoses": ["I10", "E11.9"],
  "procedures": ["31.1"],
  "age": 65,
  "gender": "男",
  "admission_dept": "呼吸内科",
  "drg_code": "EJ11"
}
```

### sample_changes.json

编码变更示例（12 条），用于测试风险评分和因果图谱分析。

**风险级别分布：**
- 高风险（HIGH）：4 条 — 主要诊断跨MDC变更、手术操作导致分组切换
- 中风险（MEDIUM）：4 条 — 手术操作替换、多诊断联动
- 低风险（LOW）：4 条 — 同组内编码微调、诊断顺序调整

**字段说明：**

| 字段 | 类型 | 说明 |
|------|------|------|
| `change_id` | string | 变更编号 |
| `description` | string | 变更描述 |
| `risk_level` | string | 风险级别（HIGH/MEDIUM/LOW） |
| `original` | object | 原始编码组合 |
| `modified` | object | 修改后编码组合 |
| `expected_drg_change` | string | 预期DRG变化 |
| `leverage_codes` | array[string] | 高杠杆编码（导致分组变化的关键编码） |

**original/modified 内部结构：**

| 字段 | 类型 | 说明 |
|------|------|------|
| `main_diagnosis` | string | 主要诊断编码 |
| `other_diagnoses` | array[string] | 其他诊断编码列表 |
| `procedures` | array[string] | 手术操作编码列表 |

**示例：**

```json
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
}
```

### drg_rules_sample.yaml

简化版 CHS-DRG 分组规则（10 条），覆盖多个 MDC、ADRG、DRG 层级。

**结构说明：**

每条规则包含：
- `mdc_code` / `mdc_name`：MDC大类编码和名称
- `adrg_code` / `adrg_name`：ADRG组编码和名称
- `drg_code` / `drg_name`：DRG细分组编码和名称
- `mdc_to_adrg_condition`：从MDC到ADRG的入组条件
- `adrg_to_drg_condition`：从ADRG到DRG的条件
- `drg_attributes.weight`：DRG权重

**条件表达式语法：**

| 表达式 | 说明 |
|--------|------|
| `has_diagnosis:J*` | 包含以J开头的诊断编码 |
| `has_procedure:31.1` | 包含31.1手术操作编码 |
| `not_has_procedure:31.1` | 不包含31.1手术操作编码 |
| `age >= 0` | 年龄条件 |
| `*` | 任意条件 |

## 如何重新生成数据

```bash
# 进入项目目录
cd drg-coding-causality-graph

# 重新生成所有示例数据（使用默认种子42）
python -m dr_g_causal.data_generator --regenerate

# 使用自定义种子重新生成
python -m dr_g_causal.data_generator --regenerate --seed 12345
```

## 数据使用

```python
from dr_g_causal.data_loader import DataLoader

loader = DataLoader()

# 加载病案数据
records = loader.load_json("data/sample_records.json")
print(f"加载了 {len(records)} 条病案记录")

# 加载编码变更示例
import json
with open("data/sample_changes.json", encoding="utf-8") as f:
    changes = json.load(f)
print(f"加载了 {len(changes)} 条编码变更示例")
```

## 注意事项

- 示例数据为模拟数据，用于开发和测试，不对应真实患者
- 编码分布经过简单统计模拟，不代表真实医院编码分布
- 风险级别为预设值，实际使用时由系统根据因果图谱计算