#!/bin/bash
# DRG编码因果图谱与变更风险预测系统 - 构建入口脚本
# 支持 Python CLI / TypeScript CLI / Web API / Python API 的统一构建和运行

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

show_help() {
    echo "DRG编码因果图谱与变更风险预测系统 - 可用命令"
    echo ""
    echo "  ./run.sh install-python    安装 Python 依赖并验证包安装"
    echo "  ./run.sh python-cli        运行 Python CLI（先安装 Python 依赖）"
    echo "  ./run.sh install-ts        安装 Node.js/TypeScript 依赖并构建"
    echo "  ./run.sh ts-cli            运行 TypeScript CLI（先安装 TypeScript 依赖）"
    echo "  ./run.sh web               启动 TypeScript Web 服务（默认端口 3000）"
    echo "  ./run.sh python-api        启动 Python FastAPI 服务（默认端口 8000）"
    echo "  ./run.sh test              运行所有测试（pytest + jest）"
    echo "  ./run.sh all-install       安装 Python 和 Node.js 全部依赖"
    echo "  ./run.sh clean             清理构建产物和缓存"
    echo ""
}

install_python() {
    echo "安装 Python 依赖..."
    cd "$SCRIPT_DIR" && pip install -e .
    echo "Python 包安装完成，验证: drg-causal --help"
    drg-causal --help
}

run_python_cli() {
    echo "运行 Python CLI..."
    drg-causal --help
}

install_ts() {
    echo "安装 Node.js/TypeScript 依赖..."
    cd "$SCRIPT_DIR/src/ts" && npm install
    echo "构建 TypeScript 项目..."
    cd "$SCRIPT_DIR/src/ts" && npm run build
    echo "TypeScript 构建完成，验证: node dist/cli/index.js --help"
    node dist/cli/index.js --help
}

run_ts_cli() {
    echo "运行 TypeScript CLI..."
    node dist/cli/index.js --help
}

start_web() {
    echo "启动 TypeScript Web 服务（端口 3000）..."
    cd "$SCRIPT_DIR/src/ts" && npm start
}

start_python_api() {
    echo "启动 Python FastAPI 服务（端口 8000）..."
    cd "$SCRIPT_DIR/src/python" && uvicorn api_server:app --host 0.0.0.0 --port 8000
}

run_tests() {
    echo "运行 Python pytest..."
    cd "$SCRIPT_DIR/src/python" && pytest -v
    echo "运行 TypeScript jest..."
    cd "$SCRIPT_DIR/src/ts" && npm test
}

all_install() {
    install_python
    install_ts
    echo "全部依赖安装完成！"
}

clean() {
    echo "清理 Python 构建产物..."
    find "$SCRIPT_DIR" -type f -name "*.pyc" -delete 2>/dev/null || true
    find "$SCRIPT_DIR" -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
    find "$SCRIPT_DIR" -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
    find "$SCRIPT_DIR" -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
    echo "清理 Node.js 构建产物..."
    rm -rf "$SCRIPT_DIR/src/ts/dist"
    rm -rf "$SCRIPT_DIR/src/ts/node_modules/.cache"
    echo "清理完成！"
}

case "${1:-help}" in
    install-python)
        install_python
        ;;
    python-cli)
        install_python
        run_python_cli
        ;;
    install-ts)
        install_ts
        ;;
    ts-cli)
        install_ts
        run_ts_cli
        ;;
    web)
        install_ts
        start_web
        ;;
    python-api)
        install_python
        start_python_api
        ;;
    test)
        install_python
        install_ts
        run_tests
        ;;
    all-install)
        all_install
        ;;
    clean)
        clean
        ;;
    help|--help|-h)
        show_help
        ;;
    *)
        echo "未知命令: $1"
        show_help
        exit 1
        ;;
esac