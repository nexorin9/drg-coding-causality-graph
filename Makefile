# DRG编码因果图谱与变更风险预测系统 - 构建入口
# 支持 Python CLI / TypeScript CLI / Web API / Python API 的统一构建和运行

.PHONY: help python-cli ts-cli web python-api test all-install clean install-python install-ts

# 默认目标
help:
	@echo "DRG编码因果图谱与变更风险预测系统 - 可用命令"
	@echo ""
	@echo "  make install-python    安装 Python 依赖并验证包安装"
	@echo "  make python-cli       运行 Python CLI（先安装 Python 依赖）"
	@echo "  make install-ts       安装 Node.js/TypeScript 依赖并构建"
	@echo "  make ts-cli           运行 TypeScript CLI（先安装 TypeScript 依赖）"
	@echo "  make web              启动 TypeScript Web 服务（默认端口 3000）"
	@echo "  make python-api       启动 Python FastAPI 服务（默认端口 8000）"
	@echo "  make test             运行所有测试（pytest + jest）"
	@echo "  make all-install      安装 Python 和 Node.js 全部依赖"
	@echo "  make clean            清理构建产物和缓存"
	@echo ""

# 安装 Python 依赖
install-python:
	@echo "安装 Python 依赖..."
	cd src/python && pip install -e .
	@echo "Python 包安装完成，验证: drg-causal --help"
	drg-causal --help

# 运行 Python CLI
python-cli: install-python
	@echo "运行 Python CLI..."
	drg-causal --help

# 安装 Node.js/TypeScript 依赖并构建
install-ts:
	@echo "安装 Node.js/TypeScript 依赖..."
	cd src/ts && npm install
	@echo "构建 TypeScript 项目..."
	cd src/ts && npm run build
	@echo "TypeScript 构建完成，验证: node dist/cli/index.js --help"
	node dist/cli/index.js --help

# 运行 TypeScript CLI
ts-cli: install-ts
	@echo "运行 TypeScript CLI..."
	node dist/cli/index.js --help

# 启动 TypeScript Web 服务
web: install-ts
	@echo "启动 TypeScript Web 服务（端口 3000）..."
	cd src/ts && npm start

# 启动 Python FastAPI 服务
python-api: install-python
	@echo "启动 Python FastAPI 服务（端口 8000）..."
	cd src/python && uvicorn api_server:app --host 0.0.0.0 --port 8000

# 运行所有测试
test: install-python install-ts
	@echo "运行 Python pytest..."
	cd src/python && pytest -v
	@echo "运行 TypeScript jest..."
	cd src/ts && npm test

# 安装 Python 和 Node.js 全部依赖
all-install: install-python install-ts
	@echo "全部依赖安装完成！"

# 清理构建产物和缓存
clean:
	@echo "清理 Python 构建产物..."
	rm -rf src/python/*.pyc src/python/dr_g_causal/__pycache__
	rm -rf src/python/.pytest_cache
	rm -rf tests/__pycache__ tests/.pytest_cache
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	@echo "清理 Node.js 构建产物..."
	rm -rf src/ts/dist src/ts/node_modules/.cache
	rm -rf node_modules 2>/dev/null || true
	@echo "清理完成！"