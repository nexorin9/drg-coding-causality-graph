# DRG编码因果图谱 - 使用案例

本文档包含 DRG 编码变更风险分析系统的典型使用案例，帮助用户理解如何应用本系统进行编码审核和风险评估。

## 案例列表

| 案例 | 文件 | 风险等级 | 描述 |
|------|------|----------|------|
| 1 | [case1_high_risk_diagnosis_change.md](case1_high_risk_diagnosis_change.md) | HIGH | 主要诊断跨MDC变更（肺炎→心脏病） |
| 2 | [case2_procedure_code_change.md](case2_procedure_code_change.md) | MEDIUM | 手术操作编码变更（造影→支架） |
| 3 | [case3_low_risk_same_subgroup.md](case3_low_risk_same_subgroup.md) | LOW | 同亚组编码精确化（J18.9→J18.8） |
| 4 | [case4_diabetes_complication_change.md](case4_diabetes_complication_change.md) | HIGH | 糖尿病亚型编码变更（E11→E14） |
| 5 | [case5_orthopedic_procedure_change.md](case5_orthopedic_procedure_change.md) | HIGH | 骨科手术入路变更（开放→闭合复位） |

## 案例数据说明

### sample_changes.json 示例说明

项目中 `data/sample_changes.json` 包含 12 个编码变更示例：

| change_id | 风险等级 | 说明 |
|-----------|----------|------|
| CHG001 | HIGH | 主要诊断从肺炎(J18.9)变更为心脏病(I25.1)，跨MDC |
| CHG002 | HIGH | 糖尿病亚型从E11.9变更为E14.9，导致分组权重下降 |
| CHG003 | HIGH | 心血管手术从冠脉支架(36.1)变更为单纯造影(36.0)，权重下降 |
| CHG004 | MEDIUM | 呼吸系统病例增加气管切开(31.1)，触发手术分组规则 |
| CHG005 | MEDIUM | 消化系统病例增加并发症K21.0作为其他诊断 |
| CHG006 | MEDIUM | 泌尿系统手术从碎石(55.1)变更为其他泌尿手术(55.2) |
| CHG007 | LOW | 主要诊断从J18.9变更为J18.8（同一亚组） |
| CHG008 | LOW | 其他诊断列表顺序调整，分组不变 |
| CHG009 | LOW | 新生儿病例年龄精确化，不影响编码 |
| CHG010 | LOW | 消化系统病例增加非关键操作(45.4胃肠检查) |
| CHG011 | MEDIUM | 糖尿病病例增加心血管并发症作为其他诊断 |
| CHG012 | HIGH | 骨科手术从开放复位(79.0)变更为闭合复位(79.1) |

### 为什么这些是高风险变更？

**CHG001** (风险评分 ~9.2)
- 主要诊断从呼吸系统(J18.9)切换到循环系统(I25.1)
- 导致MDC从E变为F，是最根本的分组变更
- 可能导致整个病例的DRG入组逻辑完全不同

**CHG002** (风险评分 ~8.0)
- 糖尿病编码从E11(2型)变更为E14(未特指)
- 分组从JJ21(伴并发症，权重1.0)降至JJ22(不伴并发症，权重0.7)
- 权重下降0.3，直接影响医院收入

**CHG003** (风险评分 ~7.5)
- 手术从冠脉支架(36.1)变更为冠脉造影(36.0)
- 分组从FJ11(权重3.0)降至FJ12(权重2.5)
- 权重下降0.5，是手术级别变更的典型案例

**CHG012** (风险评分 ~7.8)
- 骨科手术从开放复位(79.0)变更为闭合复位(79.1)
- 分组从IJ11(权重2.2)降至IJ12(权重1.8)
- 开放vs闭合是手术分级的重要依据

## 快速开始

### 单病例查询

```bash
# Python CLI
drg-causal --original 'J18.9;I10' --modified 'J18.8;I10'

# TypeScript CLI
node dist/cli/index.js query --original 'J18.9;I10' --modified 'J18.8;I10'
```

### 批量查询

```bash
# 使用示例数据文件
drg-causal --batch data/sample_changes.json --json

# 使用curl调用API
curl -X POST http://localhost:8000/api/batch \
  -H "Content-Type: application/json" \
  -d '{"items": [
    {"original_codes": "J18.9", "modified_codes": "J18.8"},
    {"original_codes": "I25.1;36.0", "modified_codes": "I25.1;36.1"}
  ]}'
```

## 应用场景

### 1. 病案首页质控
在病案提交前，审核编码变更对DRG分组的影响，识别高风险变更。

### 2. 编码审核
编码人员提交编码修改前，评估修改风险，避免低码高编或高码低编。

### 3. DRG亏损分析
分析历史病例中高风险编码变更，识别亏损原因，改进编码质量。

### 4. 临床沟通
将风险评估结果用于临床医生与编码人员的沟通，提供客观的数据支持。

## 数据格式

### 编码格式

```
主诊断[,其他诊断1,其他诊断2,...];[手术1,手术2,...]
```

示例：
- `J18.9` - 主诊断肺炎，无其他诊断，无手术
- `J18.9;I10` - 主诊断肺炎，其他诊断高血压
- `I25.1;I10;36.1` - 主诊断心脏病，其他诊断高血压，手术冠脉支架植入

### 批量数据格式

```json
{
  "change_id": "CHG001",
  "original": {
    "main_diagnosis": "J18.9",
    "other_diagnoses": ["I10", "E11.9"],
    "procedures": []
  },
  "modified": {
    "main_diagnosis": "I25.1",
    "other_diagnoses": ["I10", "E11.9"],
    "procedures": []
  }
}
```

## 支持

如有问题或建议，请提交 Issue 或联系开发团队。