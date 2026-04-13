#!/usr/bin/env node

/**
 * DRG编码因果图谱 - TypeScript CLI 管理工具
 *
 * 通过子进程调用 Python drg-causal 命令实现核心逻辑，
 * 结果解析为结构化数据后输出。
 */

import { Command } from 'commander';
import { spawn } from 'child_process';
import * as fs from 'fs';
import * as path from 'path';
import * as readline from 'readline';
import {
  runBatchWithProgress,
  queryTaskStatus,
  pollTaskStatus,
  ProgressBar,
} from './batch.js';

// CLI 版本号
const CLI_VERSION = '0.1.0';

/**
 * 配置项类型
 */
interface Config {
  DRG_RULES_PATH: string;
  LOG_LEVEL: string;
  PYTHON_CMD: string;
  API_URL?: string;
  API_KEY?: string;
}

/**
 * 查询结果类型
 */
export interface QueryResult {
  original_codes: string;
  modified_codes: string;
  change_detected: boolean;
  change_type: string;
  risk_score: {
    score: number;
    level: string;
    leverage_codes: Array<{
      code: string;
      code_type: string;
      change_type: string;
      description: string;
    }>;
    historical_prob: number;
    adverse_drg_change: boolean;
    explanation?: string;
  };
  leverage_codes: Array<{
    code: string;
    code_type: string;
    change_type: string;
    description: string;
  }>;
}

/**
 * 批量处理结果类型
 */
export interface BatchResult {
  total_records: number;
  high_risk_count: number;
  medium_risk_count: number;
  low_risk_count: number;
  results: Array<{
    record_id: string;
    risk_score: {
      score: number;
      level: string;
    };
  }>;
}

/**
 * CLI 结果类型
 */
export interface CliResult {
  success: boolean;
  data?: QueryResult | BatchResult;
  error?: string;
  code?: string;
  details?: Record<string, unknown>;
}

/**
 * 网络/子进程错误类型
 */
interface NetworkError {
  code: string;
  message: string;
  retriable: boolean;
}

/**
 * 解析网络/子进程错误
 */
function parseNetworkError(error: unknown): NetworkError {
  if (error instanceof Error) {
    const msg = error.message.toLowerCase();

    // Python 未找到
    if (msg.includes('python') && (msg.includes('not found') || msg.includes('找不到'))) {
      return {
        code: 'PYTHON_NOT_FOUND',
        message: `无法找到 Python 解释器：${error.message}`,
        retriable: false,
      };
    }

    // 子进程错误
    if (msg.includes('enoent') || msg.includes('no such file')) {
      return {
        code: 'PROCESS_ERROR',
        message: `子进程执行失败：${error.message}`,
        retriable: false,
      };
    }

    // 网络连接错误
    if (msg.includes('econnrefused') || msg.includes('connection refused')) {
      return {
        code: 'CONNECTION_REFUSED',
        message: `无法连接到服务器，请确保 API 服务已启动`,
        retriable: true,
      };
    }

    if (msg.includes('etimedout') || msg.includes('timeout')) {
      return {
        code: 'CONNECTION_TIMEOUT',
        message: `连接超时，请检查网络或服务器状态`,
        retriable: true,
      };
    }

    if (msg.includes('enotfound') || msg.includes('dns')) {
      return {
        code: 'NETWORK_ERROR',
        message: `网络错误：${error.message}`,
        retriable: true,
      };
    }

    // 默认子进程错误
    return {
      code: 'SUBPROCESS_ERROR',
      message: `子进程执行失败：${error.message}`,
      retriable: false,
    };
  }

  return {
    code: 'UNKNOWN_ERROR',
    message: `未知错误：${String(error)}`,
    retriable: false,
  };
}

/**
 * 格式化网络/子进程错误输出
 */
function formatNetworkError(error: NetworkError): void {
  const bold = '\x1b[1m';
  const reset = '\x1b[0m';
  const red = '\x1b[31m';
  const yellow = '\x1b[33m';
  const cyan = '\x1b[36m';

  console.error(`\n${bold}${red}错误 [${error.code}]${reset}`);
  console.error(`${error.message}`);

  if (error.retriable) {
    console.error(`\n${yellow}提示：此错误可重试，请检查网络连接或服务器状态${reset}`);
    console.error(`${cyan}例如：等待几秒后重新执行，或检查 API 服务是否正常运行${reset}`);
  } else {
    console.error(`\n${yellow}提示：此问题需要手动解决，请检查配置和安装${reset}`);
  }
}

/**
 * 默认配置
 */
const DEFAULT_CONFIG: Config = {
  DRG_RULES_PATH: '../../data/drg_rules_sample.yaml',
  LOG_LEVEL: 'info',
  PYTHON_CMD: 'python',
};

/**
 * 获取配置文件路径
 */
function getConfigPath(): string {
  const homeDir = process.env.HOME || process.env.USERPROFILE || '';
  return path.join(homeDir, '.drg-causal-ts-config.json');
}

/**
 * 加载配置
 */
export function loadConfig(): Config {
  const configPath = getConfigPath();
  const config: Config = { ...DEFAULT_CONFIG };

  // 从环境变量覆盖
  if (process.env.DRG_RULES_PATH) {
    config.DRG_RULES_PATH = process.env.DRG_RULES_PATH;
  }
  if (process.env.LOG_LEVEL) {
    config.LOG_LEVEL = process.env.LOG_LEVEL;
  }
  if (process.env.PYTHON_CMD) {
    config.PYTHON_CMD = process.env.PYTHON_CMD;
  }
  if (process.env.API_URL) {
    config.API_URL = process.env.API_URL;
  }
  if (process.env.API_KEY) {
    config.API_KEY = process.env.API_KEY;
  }

  // 从配置文件覆盖
  if (fs.existsSync(configPath)) {
    try {
      const fileConfig = JSON.parse(fs.readFileSync(configPath, 'utf-8'));
      Object.assign(config, fileConfig);
    } catch (e) {
      console.warn(`警告: 无法读取配置文件 ${configPath}: ${e}`);
    }
  }

  return config;
}

/**
 * 保存配置
 */
export function saveConfig(config: Partial<Config>): void {
  const configPath = getConfigPath();
  const currentConfig = loadConfig();
  const newConfig = { ...currentConfig, ...config };

  try {
    fs.writeFileSync(configPath, JSON.stringify(newConfig, null, 2), 'utf-8');
    console.log(`配置已保存到 ${configPath}`);
  } catch (e) {
    console.error(`错误: 无法保存配置文件: ${e}`);
    process.exit(1);
  }
}

/**
 * 运行 Python 命令并获取输出
 */
function runPythonCommand(args: string[]): Promise<string> {
  return new Promise((resolve, reject) => {
    const config = loadConfig();
    const pythonCmd = config.PYTHON_CMD;

    const proc = spawn(pythonCmd, args, {
      stdio: ['pipe', 'pipe', 'pipe'],
      shell: true,
    });

    let stdout = '';
    let stderr = '';

    proc.stdout.on('data', (data) => {
      stdout += data.toString();
    });

    proc.stderr.on('data', (data) => {
      stderr += data.toString();
    });

    proc.on('close', (code) => {
      if (code !== 0 && stderr) {
        // 尝试解析错误响应
        try {
          const errorJson = JSON.parse(stderr);
          if (errorJson.error) {
            reject(new Error(errorJson.error));
            return;
          }
        } catch {
          // 不是 JSON 格式，使用原始错误信息
        }
        reject(new Error(stderr));
      } else {
        resolve(stdout);
      }
    });

    proc.on('error', (err) => {
      // 使用友好的错误信息
      const networkErr = parseNetworkError(err);
      const friendlyError = new Error(networkErr.message);
      (friendlyError as any).code = networkErr.code;
      (friendlyError as any).retriable = networkErr.retriable;
      reject(friendlyError);
    });
  });
}

/**
 * 解析 Python JSON 输出
 */
export function parsePythonOutput(jsonStr: string): CliResult {
  try {
    const data = JSON.parse(jsonStr);
    return { success: true, data };
  } catch (e) {
    return { success: false, error: `JSON 解析失败: ${e}\n原始输出: ${jsonStr.substring(0, 500)}` };
  }
}

/**
 * 格式化输出查询结果（彩色）
 */
function formatQueryResult(result: QueryResult, options: { json: boolean; verbose: boolean }): void {
  if (options.json) {
    console.log(JSON.stringify(result, null, 2));
    return;
  }

  const riskLevelColors: Record<string, string> = {
    HIGH: '\x1b[31m',   // 红色
    MEDIUM: '\x1b[33m', // 黄色
    LOW: '\x1b[32m',    // 绿色
  };
  const reset = '\x1b[0m';
  const bold = '\x1b[1m';

  console.log('\n' + '=' .repeat(60));
  console.log(bold + 'DRG 编码变更风险查询结果' + reset);
  console.log('=' .repeat(60));

  console.log(`${bold}原始编码:${reset} ${result.original_codes}`);
  console.log(`${bold}修改后编码:${reset} ${result.modified_codes}`);
  console.log(`${bold}变更检测:${reset} ${result.change_detected ? '是' : '否'} (${result.change_type})`);

  console.log('-'.repeat(60));

  const levelColor = riskLevelColors[result.risk_score.level] || '';
  console.log(`${bold}风险等级:${reset} ${levelColor}${result.risk_score.level}${reset} (分数: ${result.risk_score.score.toFixed(1)}/10)`);
  console.log(`${bold}历史不利变化概率:${reset} ${(result.risk_score.historical_prob * 100).toFixed(1)}%`);
  console.log(`${bold}不利 DRG 变化:${reset} ${result.risk_score.adverse_drg_change ? '是' : '否'}`);

  console.log('-'.repeat(60));

  if (result.risk_score.explanation) {
    console.log(result.risk_score.explanation);
  }

  if (options.verbose && result.leverage_codes && result.leverage_codes.length > 0) {
    console.log(`\n${bold}高杠杆编码:${reset}`);
    for (const lc of result.leverage_codes) {
      const typeStr = lc.code_type === 'diagnosis' ? '诊断' : '手术';
      const changeStr = { added: '新增', removed: '删除', modified: '修改' }[lc.change_type] || lc.change_type;
      console.log(`  - [${typeStr}] ${lc.code} (${changeStr}): ${lc.description}`);
    }
  }

  console.log('=' .repeat(60) + '\n');
}

/**
 * 格式化输出批量处理结果
 */
function formatBatchResult(result: BatchResult, options: { json: boolean }): void {
  if (options.json) {
    console.log(JSON.stringify(result, null, 2));
    return;
  }

  const bold = '\x1b[1m';
  const reset = '\x1b[0m';
  const highColor = '\x1b[31m';
  const mediumColor = '\x1b[33m';
  const lowColor = '\x1b[32m';

  console.log('\n' + '=' .repeat(60));
  console.log(bold + 'DRG 批量处理结果' + reset);
  console.log('=' .repeat(60));

  console.log(`${bold}总记录数:${reset} ${result.total_records}`);
  console.log(`${bold}高风险:${reset} ${highColor}${result.high_risk_count}${reset}`);
  console.log(`${bold}中风险:${reset} ${mediumColor}${result.medium_risk_count}${reset}`);
  console.log(`${bold}低风险:${reset} ${lowColor}${result.low_risk_count}${reset}`);

  console.log('=' .repeat(60) + '\n');
}

/**
 * 查询子命令
 */
function createQueryCommand(): Command {
  const cmd = new Command('query');
  cmd
    .description('单编码对变更风险查询')
    .requiredOption('--original <codes>', '原始编码（格式：主诊断,其他诊断;手术1,手术2）')
    .requiredOption('--modified <codes>', '修改后编码（格式：主诊断,其他诊断;手术1,手术2）')
    .option('--json', '输出 JSON 格式结果', false)
    .option('--verbose, -v', '详细输出模式', false)
    .option('--rules <path>', 'DRG 规则文件路径')
    .option('--age <number>', '患者年龄', '0')
    .option('--gender <male|female>', '患者性别', '')
    .action(async (options) => {
      try {
        const config = loadConfig();
        const rulesPath = options.rules || config.DRG_RULES_PATH;

        // 构建 Python 命令参数
        const args: string[] = [
          '-m', 'dr_g_causal.cli',
          '--original', options.original,
          '--modified', options.modified,
          '--json',
          '--rules', rulesPath,
        ];

        if (options.verbose) {
          args.push('--verbose');
        }

        const output = await runPythonCommand(args);
        const parsed = parsePythonOutput(output);

        if (!parsed.success || !parsed.data) {
          console.error('查询失败:', parsed.error);
          process.exit(1);
        }

        formatQueryResult(parsed.data as QueryResult, { json: options.json, verbose: options.verbose });
      } catch (e) {
        const err = e as Error & { retriable?: boolean };
        if (err.retriable) {
          const networkErr = parseNetworkError(e);
          formatNetworkError(networkErr);
        } else {
          console.error('查询执行失败:', (e as Error).message);
        }
        process.exit(1);
      }
    });

  return cmd;
}

/**
 * 批量处理子命令
 */
function createBatchCommand(): Command {
  const cmd = new Command('batch');
  cmd
    .description('批量处理 CSV/JSON 文件')
    .requiredOption('--file <path>', '批量文件路径')
    .option('--json', '输出 JSON 格式结果', false)
    .option('--rules <path>', 'DRG 规则文件路径')
    .option('--verbose, -v', '详细输出模式', false)
    .option('--concurrency <n>', '并发数（默认 5）', '5')
    .option('--async', '使用异步 API 提交任务（通过 /api/batch/async）', false)
    .option('--task-id <id>', '查询异步任务状态', '')
    .action(async (options) => {
      try {
        const config = loadConfig();
        const rulesPath = options.rules || config.DRG_RULES_PATH;
        const concurrency = parseInt(options.concurrency) || 5;

        // 查询任务状态模式
        if (options.taskId) {
          const apiUrl = config.API_URL || 'http://localhost:8000';
          const apiKey = config.API_KEY;
          console.log(`查询任务状态: ${options.taskId}`);
          const status = await queryTaskStatus(apiUrl, options.taskId, apiKey);
          console.log(`状态: ${status.status}`);
          console.log(`进度: ${status.processed}/${status.total} (${status.progress}%)`);
          if (status.status === 'completed' && status.results) {
            console.log(`已完成，结果条数: ${status.results.length}`);
          }
          if (status.error) {
            console.error(`错误: ${status.error}`);
          }
          return;
        }

        // 检查文件是否存在
        if (!fs.existsSync(options.file)) {
          console.error(`错误: 文件不存在: ${options.file}`);
          process.exit(1);
        }

        // 异步模式：通过 API 提交任务后轮询
        if (options.async) {
          const apiUrl = config.API_URL || 'http://localhost:8000';
          const apiKey = config.API_KEY;
          const fileContent = fs.readFileSync(options.file, 'utf-8');
          const items = JSON.parse(fileContent);

          console.log(`提交批量任务到 ${apiUrl}，共 ${items.length} 条记录...`);
          const response = await fetch(`${apiUrl}/api/batch/async`, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              ...(apiKey ? { 'X-API-Key': apiKey } : {}),
            },
            body: JSON.stringify({ items }),
          });

          if (!response.ok) {
            const err = await response.json().catch(() => ({})) as { detail?: string };
            throw new Error(err.detail || `HTTP ${response.status}`);
          }

          const respBody = await response.json() as { task_id: string; message: string };
          const { task_id, message } = respBody;
          console.log(message);
          console.log(`任务ID: ${task_id}`);
          console.log('开始轮询进度...\n');

          const finalStatus = await pollTaskStatus(
            apiUrl,
            task_id,
            apiKey,
            1000,
            (status) => {
              process.stdout.write(
                `\r进度: ${status.processed}/${status.total} (${status.progress}%)`
              );
            }
          );

          console.log(`\n任务完成! 状态: ${finalStatus.status}`);
          if (finalStatus.risk_distribution) {
            console.log(`高风险: ${finalStatus.risk_distribution.high || 0}`);
            console.log(`中风险: ${finalStatus.risk_distribution.medium || 0}`);
            console.log(`低风险: ${finalStatus.risk_distribution.low || 0}`);
          }
          return;
        }

        // 同步模式：直接调用 Python CLI，带进度条
        await runBatchWithProgress(options.file, config.PYTHON_CMD, rulesPath, concurrency);
      } catch (e) {
        const err = e as Error & { retriable?: boolean };
        if (err.retriable) {
          const networkErr = parseNetworkError(e);
          formatNetworkError(networkErr);
        } else {
          console.error('批量处理执行失败:', (e as Error).message);
        }
        process.exit(1);
      }
    });

  return cmd;
}

/**
 * 配置管理子命令
 */
function createConfigCommand(): Command {
  const cmd = new Command('config');
  cmd
    .description('管理配置项');

  // 显示配置
  cmd
    .command('show')
    .description('显示当前配置')
    .action(() => {
      const config = loadConfig();
      console.log('当前配置:');
      console.log(JSON.stringify(config, null, 2));
    });

  // 设置配置
  cmd
    .command('set <key> <value>')
    .description('设置配置项')
    .action((key, value) => {
      const validKeys = ['DRG_RULES_PATH', 'LOG_LEVEL', 'PYTHON_CMD', 'API_URL', 'API_KEY'];
      if (!validKeys.includes(key)) {
        console.error(`错误: 无效的配置项 '${key}'。有效项: ${validKeys.join(', ')}`);
        process.exit(1);
      }
      saveConfig({ [key]: value });
    });

  // 获取配置
  cmd
    .command('get <key>')
    .description('获取配置项值')
    .action((key) => {
      const config = loadConfig();
      if (key in config) {
        console.log(`${key}=${config[key as keyof Config]}`);
      } else {
        console.error(`错误: 配置项 '${key}' 不存在`);
        process.exit(1);
      }
    });

  return cmd;
}

/**
 * 主程序入口
 */
function main(): void {
  const program = new Command();

  program
    .name('drg-causal-ts')
    .description('DRG编码因果图谱与变更风险预测系统 - TypeScript CLI')
    .version(CLI_VERSION);

  // 添加子命令
  program.addCommand(createQueryCommand());
  program.addCommand(createBatchCommand());
  program.addCommand(createConfigCommand());

  // 全局选项
  program
    .option('--python-cmd <cmd>', 'Python 命令', 'python')
    .hook('preAction', (thisCommand) => {
      const opts = thisCommand.opts();
      if (opts.pythonCmd) {
        process.env.PYTHON_CMD = opts.pythonCmd;
      }
    });

  program.parse(process.argv);
}

// 导出供测试使用
export { formatQueryResult, formatBatchResult };

// 运行主程序
main();