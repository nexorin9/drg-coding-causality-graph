# DRG Coding Causality Graph and Change Risk Prediction System

## Project Overview

The DRG (Diagnosis Related Groups) Coding Causality Graph and Change Risk Prediction System — reversely models DRG/ADRG grouping rules into a causality graph, inputs medical record front-page code combinations, enumerates grouping paths, identifies "high-leverage codes" — codes where minor adjustments to a field can cause significant jumps in grouping results, outputs change risk lists and explanatory text, supporting coders in anticipating modification risks and reducing DRG losses due to improper coding.

Core modules: Python data adapter layer + Causal graph engine + Enumeration detection engine + Risk scoring engine + TypeScript/Node.js CLI + Web visualization dashboard.

## Core Features

- **Causal Graph Engine**: Based on CHS-DRG grouping rules, models "inclusion conditions" and "exclusion conditions" as causal graph structures
- **Enumeration Detection Engine**: Given original and modified code pairs, traverses the causal graph to find grouping path differences
- **Risk Scoring Engine**: Calculates the probability of unfavorable grouping changes after code modifications
- **Python CLI**: Full command-line interface supporting single case queries and batch processing
- **TypeScript CLI**: Cross-platform command-line tool with a more user-friendly interactive experience
- **Web Visualization Dashboard**: Browser-based risk assessment and result display

## Technical Architecture

```
drg-coding-causality-graph/
├── src/
│   ├── python/              # Python Engine
│   │   ├── dr_g_causal/      # Core Package
│   │   │   ├── data_adapter.py       # ICD Code Standardization
│   │   │   ├── data_loader.py        # Medical Record Data Loading
│   │   │   ├── causal_graph_engine.py # Causal Graph Engine
│   │   │   ├── enumeration_engine.py  # Enumeration Detection Engine
│   │   │   ├── risk_scorer.py        # Risk Scoring Engine
│   │   │   ├── cli.py                # CLI Entry Point
│   │   │   └── ...
│   │   └── api_server.py    # FastAPI Service
│   └── ts/                   # TypeScript CLI + Web
│       ├── cli/              # TypeScript CLI
│       └── web/              # Express.js Web Service
├── data/                     # Sample Data
│   ├── sample_records.json   # Simulated Medical Record Data
│   ├── drg_rules_sample.yaml # DRG Grouping Rules
│   └── sample_changes.json   # Code Change Examples
├── docs/                     # Documentation and Cases
│   ├── README.md             # Case Index
│   ├── case1_*.md            # Case 1: Cross-MDC Changes
│   ├── case2_*.md            # Case 2: Procedure Code Changes
│   ├── case3_*.md            # Case 3: Same Subgroup Precision
│   ├── case4_*.md            # Case 4: Diabetes Code Changes
│   └── case5_*.md            # Case 5: Orthopedic Surgery Changes
└── tests/                    # Test Files
```

## Installation

### Python Environment

```bash
# Clone the project
git clone <repo-url>
cd drg-coding-causality-graph

# Install dependencies
pip install -r requirements.txt

# Install as command-line tool
pip install -e .
```

### Node.js Environment

```bash
cd src/ts
npm install
npm run build
```

## Code Format Specification

### Basic Format

```
main_diagnosis[,other_diagnosis1,other_diagnosis2,...];[procedure1,procedure2,...]
```

- Diagnoses go before the `;` (the first one is the main diagnosis)
- Procedures go after the `;` (can be omitted if none)
- Diagnoses are separated by `,`
- Procedures are separated by `,`

### Examples

| Format | Description |
|--------|-------------|
| `J18.9` | Main diagnosis pneumonia, no other diagnoses, no procedures |
| `J18.9;I10` | Main diagnosis pneumonia, other diagnosis hypertension |
| `I25.1;I10;36.1` | Main diagnosis heart disease, other diagnosis hypertension, procedure coronary stent implantation |
| `E11.9;I10,K29.5` | Main diagnosis diabetes, other diagnoses hypertension and gastritis |

## Usage

### Python CLI (Installed Package)

```bash
# Single case query
drg-causal --original 'J18.9;I10' --modified 'J18.8;I10'

# Batch processing (JSON format)
drg-causal --batch data/sample_changes.json --json

# Batch processing (CSV format)
drg-causal --batch data/sample_changes.csv --json

# Specify DRG rules file
drg-causal --original 'J18.9' --modified 'J18.8' --rules data/drg_rules_sample.yaml

# Verbose output mode
drg-causal --original 'J18.9;I10' --modified 'J18.8;I10' --verbose

# Quiet mode (output risk level only)
drg-causal --original 'J18.9;I10' --modified 'J18.8;I10' --quiet

# View help
drg-causal --help

# Output version
drg-causal --version

# Cache management: view cache statistics
drg-causal cache --stats

# Cache management: clear cache
drg-causal cache --clear
```

### Python CLI (Not Installed, Direct Run)

```bash
cd drg-coding-causality-graph
python python_cli.py --original 'J18.9;I10' --modified 'J18.8;I10'
```

### Python CLI Output Example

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

### High-Risk Change Example Output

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

# Development mode (using tsx for faster startup)
npm run dev -- query --original 'J18.9;I10' --modified 'J18.8;I10'

# Production mode (build first then run)
node dist/cli/index.js query --original 'J18.9;I10' --modified 'J18.8;I10'

# JSON format output
node dist/cli/index.js query --original 'J18.9;I10' --modified 'J18.8;I10' --json

# Batch processing (configurable concurrency)
node dist/cli/index.js batch --file ../data/sample_changes.json --concurrency 10

# View configuration
node dist/cli/index.js config --show

# Set configuration item
node dist/cli/index.js config --set DRG_RULES_PATH=../../data/drg_rules_sample.yaml

# View help
node dist/cli/index.js --help
```

### TypeScript CLI Performance Optimization

- **Development mode startup acceleration**: Uses `tsx` instead of `ts-node`, based on esbuild for zero-config TypeScript execution, approximately 10x faster development startup
- **Batch processing concurrency control**: Controls concurrency via `--concurrency N` parameter (default 5), preventing system overload from too many child processes
- **Cache acceleration**: Query results for identical code pairs are cached, with repeated queries returning cached results directly

### TypeScript CLI Output Example (Colored Terminal)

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

### Web Service

```bash
# Start Web service
cd src/ts
npm run start

# Browser access http://localhost:3000
```

### Web Page Feature Description

1. **Single Case Query**
   - Input original code combination and modified code combination
   - Select age and gender (optional)
   - Click "Query Risk" to get analysis results

2. **Department Risk Dashboard** (Left Sidebar)
   - Display high/medium/low risk case distribution by department
   - Click department bar chart to drill down to detailed risk list

3. **Risk Score Trend** (Left Sidebar)
   - Records query history, displays risk score change trends
   - Trend chart available after 2+ queries

4. **Query History** (Left Sidebar)
   - Automatically saves last 10 query records
   - Click history record for quick re-query

5. **Batch Upload** (Left Sidebar)
   - Supports JSON and CSV format file upload
   - Real-time processing progress display
   - Supports exporting results to CSV

6. **Results Display**
   - Risk score dashboard (0-10 points)
   - High-leverage code list
   - Grouping path change description
   - Causal graph visualization (nodes = MDC/ADRG/DRG, edges = grouping paths)
   - One-click copy JSON or export CSV

### Cache Mechanism

The system has a built-in query result cache to improve batch processing performance:

- **Cache capacity**: Default 10000 entries
- **Cache TTL**: Default 1 hour
- **Cache key**: Generated from combination of original code, modified code, age, and gender
- **Eviction strategy**: LRU (Least Recently Used), automatically evicts oldest entries when capacity is exceeded

#### CLI Cache Commands

```bash
# View cache statistics
drg-causal cache --stats

# Clear cache
drg-causal cache --clear
```

#### API Cache Statistics

Batch endpoints (`/api/batch` and `/api/batch/status/{task_id}`) include `cache_stats` field in responses:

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

### Python API Service

```bash
cd src/python
uvicorn api_server:app --port 8000 --reload

# Or use convenient entry point
cd drg-coding-causality-graph
python -m uvicorn src.python.api_server:app --port 8000
```

### API Endpoint Description

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/query` | GET/POST | Single code pair query |
| `/api/batch` | POST | Batch processing (sync) |
| `/api/batch/async` | POST | Batch processing (async, returns task_id) |
| `/api/batch/status/{task_id}` | GET | Query batch task status |
| `/api/depts` | GET | Department risk dashboard data |
| `/api/depts/{dept_id}` | GET | Department drill-down details |
| `/api/health` | GET | Health check |

### API Usage Examples (curl)

```bash
# Single code pair query
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-change-me" \
  -d '{"original": "J18.9;I10", "modified": "J18.8;I10"}'

# With age and gender parameters
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-change-me" \
  -d '{"original": "J18.9;I10", "modified": "J18.8;I10", "age": 65, "gender": "M"}'

# Batch processing (sync)
curl -X POST http://localhost:8000/api/batch \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-change-me" \
  -d '{
    "items": [
      {"original_codes": "J18.9", "modified_codes": "J18.8", "record_id": "R001"},
      {"original_codes": "I25.1;36.0", "modified_codes": "I25.1;36.1", "record_id": "R002"}
    ]
  }'

# Batch processing (async)
curl -X POST http://localhost:8000/api/batch/async \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-change-me" \
  -d '{"items": [{"original_codes": "J18.9", "modified_codes": "J18.8"}]}'
# Returns: {"task_id": "uuid-string", "status_url": "/api/batch/status/uuid-string"}

# Query batch task status
curl http://localhost:8000/api/batch/status/{task_id} \
  -H "X-API-Key: dev-api-key-change-me"

# Department risk dashboard
curl http://localhost:8000/api/depts \
  -H "X-API-Key: dev-api-key-change-me"

# Department drill-down details
curl http://localhost:8000/api/depts/内科学系 \
  -H "X-API-Key: dev-api-key-change-me"

# Health check
curl http://localhost:8000/api/health
```

### API Response Format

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

## Batch Data Format

### JSON Format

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

### CSV Format

```csv
original_codes,modified_codes,record_id
J18.9,I25.1,R001
J18.9;I10,J18.8;I10,R002
I25.1;36.0,I25.1;36.1,R003
```

## Risk Level Description

| Level | Score | Description | Recommendation |
|-------|-------|-------------|----------------|
| HIGH | >= 7 | High risk, modify with caution | Requires confirmation by clinical doctor before modification |
| MEDIUM | 4-6 | Medium risk, evaluate impact | Evaluate impact on DRG weight before deciding |
| LOW | < 4 | Low risk, safe to modify | Can be modified with confidence to improve coding precision |

## DRG Grouping Rules Description

The system includes a simplified CHS-DRG grouping rules (see `data/drg_rules_sample.yaml`), containing the following MDCs:

| MDC | Name | Example DRG |
|-----|------|-------------|
| E | Respiratory System Diseases and Dysfunction | EJ11, EJ12 |
| F | Circulatory System Diseases and Dysfunction | FJ11, FJ12 |
| G | Digestive System Diseases and Dysfunction | GJ11, GJ21 |
| I | Musculoskeletal System Diseases | IJ11 |
| J | Endocrine, Nutritional and Metabolic Diseases | JJ21, JJ22 |
| L | Kidney and Urinary Tract Diseases | LJ11 |
| B | Nervous System Diseases | BJ11 |
| M | Neoplastic Diseases | MJ11 |
| N | Infectious and Parasitic Diseases | NJ11 |
| O | Newborn Diseases | OJ11 |

## Sample Data Description

### sample_changes.json Risk Examples

| ID | Risk | Description |
|----|------|-------------|
| CHG001 | HIGH | Cross-MDC: Pneumonia → Heart Disease |
| CHG002 | HIGH | Diabetes Subtype Change: E11.9 → E14.9 |
| CHG003 | HIGH | Procedure Downgrade: Stent → Angiography |
| CHG004 | MEDIUM | Added Procedure: Tracheotomy |
| CHG005 | MEDIUM | Added Other Diagnosis |
| CHG006 | MEDIUM | Procedure Code Change |
| CHG007 | LOW | Same Subgroup Precision |
| CHG008 | LOW | Diagnosis Order Adjustment |
| CHG009 | LOW | Age Field Adjustment |
| CHG010 | LOW | Added Non-critical Procedure |
| CHG011 | MEDIUM | Added Complication |
| CHG012 | HIGH | Surgical Approach Change |

See [docs/README.md](docs/README.md) for detailed case analysis.

## Development

```bash
# Run tests
pytest

# Run Python CLI (no installation needed)
python python_cli.py --help

# Run TypeScript CLI
cd src/ts && npm run dev

# Run Python API
cd src/python && uvicorn api_server:app --port 8000

# Run Web service
cd src/ts && npm run start
```

## Project Structure

- `src/python/dr_g_causal/` - Python Core Engine
  - `data_adapter.py` - ICD Code Standardization Module
  - `data_loader.py` - Medical Record Data Loading Module
  - `causal_graph_engine.py` - Causal Graph Engine
  - `enumeration_engine.py` - Enumeration Detection Engine
  - `risk_scorer.py` - Risk Scoring Engine
  - `cli.py` - Python CLI Entry Point
- `src/ts/cli/` - TypeScript CLI Tool
- `src/ts/web/` - Web Visualization Service
- `data/` - Sample Data Files
- `docs/` - Documentation and Case Analysis
- `tests/` - Test Cases

## License

MIT License

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
