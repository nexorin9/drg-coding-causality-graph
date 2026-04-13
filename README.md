# DRG编码因果图谱与变更风险预测系统

## 项目简介

DRG（Diagnosis Related Groups，疾病诊断相关分组）编码因果图谱与变更风险预测系统 —— 将DRG/ADRG分组规则逆向建模为因果图谱，输入病案首页编码组合，枚举分组路径，识别「高杠杆编码」—— 微调某字段会导致分组结果大幅跳变的编码，输出变更风险清单和解释性文本，支持编码人员预判修改风险，降低因编码不当导致的DRG亏损。

核心模块：Python数据适配层 + 因果图谱引擎 + 枚举探测引擎 + 风险评分引擎 + TypeScript/Node.js CLI + Web可视化看板。

## 核心功能

- **因果图谱引擎**：基于 CHS-DRG 分组规则，将「入组条件」和「排除条件」建模为因果图谱结构
- **枚举探测引擎**：给定原始编码对，遍历因果图谱找出分组路径差异
- **风险评分引擎**：计算编码变更后分组发生不利变化的概率
- **Python CLI**：完整的命令行界面，支持单病例查询和批量处理
- **TypeScript CLI**：跨平台命令行工具，提供更友好的交互体验
- **Web 可视化看板**：浏览器端风险评估和结果展示

## 技术架构

```
drg-coding-causality-graph/
├── src/
│   ├── python/              # Python 引擎
│   │   ├── dr_g_causal/      # 核心包
│   │   │   ├── data_adapter.py       # ICD编码标准化
│   │   │   ├── data_loader.py        # 病案数据加载
│   │   │   ├── causal_graph_engine.py # 因果图谱引擎
│   │   │   ├── enumeration_engine.py  # 枚举探测引擎
│   │   │   ├── risk_scorer.py        # 风险评分引擎
│   │   │   ├── cli.py                # CLI入口
│   │   │   └── ...
│   │   └── api_server.py    # FastAPI 服务
│   └── ts/                   # TypeScript CLI + Web
│       ├── cli/              # TypeScript CLI
│       └── web/              # Express.js Web 服务
├── data/                     # 示例数据
│   ├── sample_records.json   # 模拟病案数据
│   ├── drg_rules_sample.yaml # DRG分组规则
│   └── sample_changes.json   # 编码变更示例
├── docs/                     # 使用文档和案例
│   ├── README.md             # 案例索引
│   ├── case1_*.md            # 案例1：跨MDC变更
│   ├── case2_*.md            # 案例2：手术编码变更
│   ├── case3_*.md            # 案例3：同亚组精确化
│   ├── case4_*.md            # 案例4：糖尿病编码变更
│   └── case5_*.md            # 案例5：骨科手术变更
└── tests/                    # 测试文件
```

## 安装

### Python 环境

```bash
# 克隆项目
git clone <repo-url>
cd drg-coding-causality-graph

# 安装依赖
pip install -r requirements.txt

# 安装为命令行工具
pip install -e .
```

### Node.js 环境

```bash
cd src/ts
npm install
npm run build
```

## 编码格式说明

### 基本格式

```
主诊断[,其他诊断1,其他诊断2,...];[手术1,手术2,...]
```

- `;` 之前为诊断编码（第一个为主诊断）
- `;` 之后为手术操作编码（无可省略时可不写）
- 诊断之间用 `,` 分隔
- 手术之间用 `,` 分隔

### 示例

| 格式 | 说明 |
|------|------|
| `J18.9` | 主诊断肺炎，无其他诊断，无手术 |
| `J18.9;I10` | 主诊断肺炎，其他诊断高血压 |
| `I25.1;I10;36.1` | 主诊断心脏病，其他诊断高血压，手术冠脉支架植入 |
| `E11.9;I10,K29.5` | 主诊断糖尿病，其他诊断高血压和胃炎 |

## 使用方法

### Python CLI（已安装包）

```bash
# 单病例查询
drg-causal --original 'J18.9;I10' --modified 'J18.8;I10'

# 批量处理（JSON格式）
drg-causal --batch data/sample_changes.json --json

# 批量处理（CSV格式）
drg-causal --batch data/sample_changes.csv --json

# 指定DRG规则文件
drg-causal --original 'J18.9' --modified 'J18.8' --rules data/drg_rules_sample.yaml

# 详细输出模式
drg-causal --original 'J18.9;I10' --modified 'J18.8;I10' --verbose

# 静默模式（只输出风险等级）
drg-causal --original 'J18.9;I10' --modified 'J18.8;I10' --quiet

# 查看帮助
drg-causal --help

# 输出版本
drg-causal --version

# 缓存管理：查看缓存统计
drg-causal cache --stats

# 缓存管理：清空缓存
drg-causal cache --clear
```

### Python CLI（未安装，直接运行）

```bash
cd drg-coding-causality-graph
python python_cli.py --original 'J18.9;I10' --modified 'J18.8;I10'
```

### Python CLI 输出示例

```
╔══════════════════════════════════════════════════════════════╗
║         DRG编码变更风险分析结果                              ║
╠══════════════════════════════════════════════════════════════╣
║  风险评分: 1.5 / 10                                         ║
║  风险等级: 🟢 LOW                                           ║
╠══════════════════════════════════════════════════════════════╣
║  分组变化: 无变化                                            ║
║  原DRG组: EJ11 (呼吸系统其他手术，伴并发症)                  ║
║  新DRG组: EJ11 (呼吸系统其他手术，伴并发症)                  ║
║  权重变化: 无变化                                            ║
╚══════════════════════════════════════════════════════════════╝

⚡ 高杠杆编码:
  (无)

📖 解释:
  主要诊断从J18.9变更为J18.8，仍在同一个DRG分组(EJ11)内。
  此变更对DRG入组和权重计算无影响，
  可放心修改以提高病历编码的准确性。
```

### 高风险变更示例输出

```
╔══════════════════════════════════════════════════════════════╗
║         DRG编码变更风险分析结果                              ║
╠══════════════════════════════════════════════════════════════╣
║  风险评分: 9.2 / 10                                         ║
║  风险等级: 🔴 HIGH                                           ║
╠══════════════════════════════════════════════════════════════╣
║  分组变化: E(呼吸系统) → F(循环系统)                        ║
║  原DRG组: EJ11 (呼吸系统其他手术，伴并发症)                  ║
║  新DRG组: FJ11 (心血管系统其他手术，伴冠脉支架植入)         ║
╚══════════════════════════════════════════════════════════════╝

⚡ 高杠杆编码:
  • main_diagnosis: J18.9 → I25.1 (影响MDC归属)

📖 解释:
  主要诊断从呼吸系统(J18.9)变更为循环系统(I25.1)，
  导致病例从MDC E(呼吸系统)切换到MDC F(循环系统)，
  DRG分组将发生根本性变化。此类跨MDC变更属于最高风险，
  建议编码人员和临床医生充分沟通确认。
```

### TypeScript CLI

```bash
cd src/ts

# 开发模式（使用 tsx 加速启动）
npm run dev -- query --original 'J18.9;I10' --modified 'J18.8;I10'

# 生产模式（先构建再运行）
node dist/cli/index.js query --original 'J18.9;I10' --modified 'J18.8;I10'

# JSON格式输出
node dist/cli/index.js query --original 'J18.9;I10' --modified 'J18.8;I10' --json

# 批量处理（可配置并发数）
node dist/cli/index.js batch --file ../data/sample_changes.json --concurrency 10

# 查看配置
node dist/cli/index.js config --show

# 设置配置项
node dist/cli/index.js config --set DRG_RULES_PATH=../../data/drg_rules_sample.yaml

# 查看帮助
node dist/cli/index.js --help
```

### TypeScript CLI 性能优化

- **开发模式启动加速**：使用 `tsx` 替代 `ts-node`，基于 esbuild 实现零配置 TypeScript 执行，开发启动速度提升约 10 倍
- **批量处理并发控制**：通过 `--concurrency N` 参数控制并发数（默认 5），避免子进程过多导致系统负载过高
- **缓存加速**：相同编码对的查询结果会被缓存，重复查询直接返回缓存结果

### TypeScript CLI 输出示例（彩色终端）

```
┌─────────────────────────────────────────────────────────────┐
│  🔍 DRG编码变更风险查询结果                                │
├─────────────────────────────────────────────────────────────┤
│  风险评分: 6.5 / 10                                        │
│  风险等级: 🟡 MEDIUM                                        │
├─────────────────────────────────────────────────────────────┤
│  原编码: I25.1;I10;36.0 → 新编码: I25.1;I10;36.1          │
│  分组: FJ12 → FJ11 (权重: 2.5 → 3.0)                     │
└─────────────────────────────────────────────────────────────┘
```

### Web 服务

```bash
# 启动 Web 服务
cd src/ts
npm run start

# 浏览器访问 http://localhost:3000
```

### Web 页面功能说明

1. **单病例查询**
   - 输入原始编码组合和修改后编码组合
   - 选择年龄和性别（可选）
   - 点击"查询风险"获取分析结果

2. **科室风险看板**（左侧栏）
   - 显示各科室高/中/低风险病例分布
   - 点击科室柱状图可钻取查看详细风险列表

3. **风险评分趋势**（左侧栏）
   - 记录查询历史，显示风险评分变化趋势
   - 查询2次以上即可显示趋势图

4. **查询历史**（左侧栏）
   - 自动保存最近10条查询记录
   - 点击历史记录可快速重新查询

5. **批量上传**（左侧栏）
   - 支持 JSON 和 CSV 格式文件上传
   - 实时显示处理进度
   - 支持导出结果 CSV

6. **结果展示**
   - 风险评分仪表盘（0-10分）
   - 高杠杆编码列表
   - 分组路径变化说明
   - 因果图谱可视化（节点=MDC/ADRG/DRG，边=分组路径）
   - 一键复制JSON或导出CSV

### 缓存机制

系统内置查询结果缓存，用于提升批量处理性能：

- **缓存容量**：默认 10000 条
- **缓存 TTL**：默认 1 小时
- **缓存键**：由原始编码、修改后编码、年龄、性别组合生成
- **淘汰策略**：LRU（最近最少使用），超出容量时自动淘汰最老条目

#### CLI 缓存命令

```bash
# 查看缓存统计信息
drg-causal cache --stats

# 清空缓存
drg-causal cache --clear
```

#### API 缓存统计

批量接口（`/api/batch` 和 `/api/batch/status/{task_id}`）的响应中包含 `cache_stats` 字段：

```json
{
  "success": true,
  "total": 10,
  "processed": 10,
  "cache_stats": {
    "hits": 3,
    "misses": 7,
    "hit_rate": 0.3,
    "size": 7,
    "max_size": 10000,
    "evictions": 0,
    "ttl_seconds": 3600
  }
}
```

### Python API 服务

```bash
cd src/python
uvicorn api_server:app --port 8000 --reload

# 或使用便捷入口
cd drg-coding-causality-graph
python -m uvicorn src.python.api_server:app --port 8000
```

### API 端点说明

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/query` | GET/POST | 单编码对查询 |
| `/api/batch` | POST | 批量处理（同步） |
| `/api/batch/async` | POST | 批量处理（异步，返回task_id） |
| `/api/batch/status/{task_id}` | GET | 查询批量任务状态 |
| `/api/depts` | GET | 科室风险看板数据 |
| `/api/depts/{dept_id}` | GET | 科室钻取详情 |
| `/api/health` | GET | 健康检查 |

### API 调用示例（curl）

```bash
# 单编码对查询
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-change-me" \
  -d '{"original": "J18.9;I10", "modified": "J18.8;I10"}'

# 带年龄性别参数
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-change-me" \
  -d '{"original": "J18.9;I10", "modified": "J18.8;I10", "age": 65, "gender": "M"}'

# 批量处理（同步）
curl -X POST http://localhost:8000/api/batch \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-change-me" \
  -d '{
    "items": [
      {"original_codes": "J18.9", "modified_codes": "J18.8", "record_id": "R001"},
      {"original_codes": "I25.1;36.0", "modified_codes": "I25.1;36.1", "record_id": "R002"}
    ]
  }'

# 批量处理（异步）
curl -X POST http://localhost:8000/api/batch/async \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-change-me" \
  -d '{"items": [{"original_codes": "J18.9", "modified_codes": "J18.8"}]}'
# 返回: {"task_id": "uuid-string", "status_url": "/api/batch/status/uuid-string"}

# 查询批量任务状态
curl http://localhost:8000/api/batch/status/{task_id} \
  -H "X-API-Key: dev-api-key-change-me"

# 科室风险看板
curl http://localhost:8000/api/depts \
  -H "X-API-Key: dev-api-key-change-me"

# 科室钻取详情
curl http://localhost:8000/api/depts/内科学系 \
  -H "X-API-Key: dev-api-key-change-me"

# 健康检查
curl http://localhost:8000/api/health
```

### API 响应格式

```json
{
  "original_codes": "J18.9;I10",
  "modified_codes": "J18.8;I10",
  "score": 1.5,
  "level": "LOW",
  "path_change": {
    "original_drg": "EJ11",
    "new_drg": "EJ11",
    "reason": "分组无变化"
  },
  "leverage_codes": [],
  "explanation": "主要诊断从J18.9变更为J18.8，仍在同一个DRG分组(EJ11)内。",
  "causal_graph_snapshot": {
    "nodes": [...],
    "edges": [...]
  }
}
```

## 批量数据格式

### JSON 格式

```json
[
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
]
```

### CSV 格式

```csv
original_codes,modified_codes,record_id
J18.9,I25.1,R001
J18.9;I10,J18.8;I10,R002
I25.1;36.0,I25.1;36.1,R003
```

## 风险等级说明

| 等级 | 分数 | 说明 | 建议 |
|------|------|------|------|
| HIGH | >= 7 | 高风险，建议谨慎修改 | 需临床医生确认后方可修改 |
| MEDIUM | 4-6 | 中等风险，需评估影响 | 建议评估对DRG权重的影响后再决定 |
| LOW | < 4 | 低风险，可安全修改 | 可放心修改以提高编码精确性 |

## DRG 分组规则说明

本系统内置 CHS-DRG 简化版分组规则（详见 `data/drg_rules_sample.yaml`），包含以下 MDC：

| MDC | 名称 | 示例 DRG |
|-----|------|----------|
| E | 呼吸系统疾病及功能障碍 | EJ11, EJ12 |
| F | 循环系统疾病及功能障碍 | FJ11, FJ12 |
| G | 消化系统疾病及功能障碍 | GJ11, GJ21 |
| I | 肌肉骨骼系统疾病 | IJ11 |
| J | 内分泌、营养和代谢疾病 | JJ21, JJ22 |
| L | 肾脏及泌尿道疾病 | LJ11 |
| B | 神经系统疾病 | BJ11 |
| M | 肿瘤疾病 | MJ11 |
| N | 传染病及寄生虫病 | NJ11 |
| O | 新生儿疾病 | OJ11 |

## 示例数据说明

### sample_changes.json 风险示例

| ID | 风险 | 说明 |
|----|------|------|
| CHG001 | HIGH | 跨MDC：肺炎→心脏病 |
| CHG002 | HIGH | 糖尿病亚型变更：E11.9→E14.9 |
| CHG003 | HIGH | 手术降级：支架→造影 |
| CHG004 | MEDIUM | 增加手术操作：气管切开 |
| CHG005 | MEDIUM | 增加其他诊断 |
| CHG006 | MEDIUM | 手术编码变更 |
| CHG007 | LOW | 同亚组精确化 |
| CHG008 | LOW | 诊断顺序调整 |
| CHG009 | LOW | 年龄字段调整 |
| CHG010 | LOW | 增加非关键操作 |
| CHG011 | MEDIUM | 增加并发症 |
| CHG012 | HIGH | 手术入路变更 |

详见 [docs/README.md](docs/README.md) 获取详细案例分析。

## 开发

```bash
# 运行测试
pytest

# 运行 Python CLI（无需安装）
python python_cli.py --help

# 运行 TypeScript CLI
cd src/ts && npm run dev

# 运行 Python API
cd src/python && uvicorn api_server:app --port 8000

# 运行 Web 服务
cd src/ts && npm run start
```

## 项目结构

- `src/python/dr_g_causal/` - Python 核心引擎
  - `data_adapter.py` - ICD编码标准化模块
  - `data_loader.py` - 病案数据加载模块
  - `causal_graph_engine.py` - 因果图谱引擎
  - `enumeration_engine.py` - 枚举探测引擎
  - `risk_scorer.py` - 风险评分引擎
  - `cli.py` - Python CLI入口
- `src/ts/cli/` - TypeScript CLI 工具
- `src/ts/web/` - Web 可视化服务
- `data/` - 示例数据文件
- `docs/` - 使用文档和案例分析
- `tests/` - 测试用例

## 许可证

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |