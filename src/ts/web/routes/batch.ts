/**
 * 批量处理路由 - /api/batch
 */

import { Router, Request, Response } from 'express';
import { spawn } from 'child_process';
import * as fs from 'fs';
import * as path from 'path';
import { fileURLToPath } from 'url';

// ESM 下 __dirname 等效实现
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const router = Router();

// 存储批量任务状态
const batchTasks: Map<string, {
  status: 'pending' | 'processing' | 'completed' | 'failed';
  progress: number;
  total: number;
  result?: unknown;
  error?: string;
}> = new Map();

/**
 * 运行 Python 批量命令
 */
function runPythonBatchCommand(args: string[]): Promise<string> {
  return new Promise((resolve, reject) => {
    const pythonCmd = process.env.PYTHON_CMD || 'python';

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
        reject(new Error(stderr));
      } else {
        resolve(stdout);
      }
    });

    proc.on('error', (err) => {
      reject(err);
    });
  });
}

/**
 * POST /api/batch - 批量文件上传和处理
 */
router.post('/', async (req: Request, res: Response) => {
  try {
    const { file_path } = req.body as { file_path?: string };

    if (!file_path) {
      res.status(400).json({
        error: 'Bad Request',
        code: 'MISSING_FILE_PATH',
        details: { message: 'file_path is required in request body' },
      });
      return;
    }

    // 检查文件是否存在
    const fileExists = fs.existsSync(file_path);
    if (!fileExists) {
      res.status(404).json({
        error: 'Not Found',
        code: 'FILE_NOT_FOUND',
        details: { message: `File not found: ${file_path}` },
      });
      return;
    }

    // 生成任务 ID
    const taskId = `batch_${Date.now()}_${Math.random().toString(36).substring(7)}`;

    // 初始化任务状态
    batchTasks.set(taskId, {
      status: 'processing',
      progress: 0,
      total: 1,
    });

    // 异步处理批量任务
    const rulesPath = process.env.DRG_RULES_PATH ||
      path.join(__dirname, '../../../../data/drg_rules_sample.yaml');

    const args: string[] = [
      '-m', 'dr_g_causal.cli',
      '--batch', file_path,
      '--json',
      '--rules', rulesPath,
    ];

    runPythonBatchCommand(args)
      .then((output) => {
        try {
          const result = JSON.parse(output);
          batchTasks.set(taskId, {
            status: 'completed',
            progress: 100,
            total: 100,
            result,
          });
        } catch {
          batchTasks.set(taskId, {
            status: 'failed',
            progress: 0,
            total: 1,
            error: 'Failed to parse result',
          });
        }
      })
      .catch((e) => {
        batchTasks.set(taskId, {
          status: 'failed',
          progress: 0,
          total: 1,
          error: (e as Error).message,
        });
      });

    res.status(202).json({
      task_id: taskId,
      status: 'pending',
      message: 'Batch task has been queued',
    });
  } catch (e) {
    res.status(500).json({
      error: 'Internal Error',
      code: 'SERVER_ERROR',
      details: { message: (e as Error).message },
    });
  }
});

/**
 * POST /api/batch/async - 异步批量处理（接受 items 数组，直接处理）
 */
router.post('/async', async (req: Request, res: Response) => {
  try {
    const { items } = req.body as { items?: Array<{
      original_codes?: string;
      modified_codes?: string;
      record_id?: string;
      age?: number;
      gender?: string;
    }> };

    if (!items || !Array.isArray(items) || items.length === 0) {
      res.status(400).json({
        error: 'Bad Request',
        code: 'MISSING_ITEMS',
        details: { message: 'items array is required and must not be empty' },
      });
      return;
    }

    // 生成任务 ID
    const taskId = `batch_async_${Date.now()}_${Math.random().toString(36).substring(7)}`;

    // 初始化任务状态
    batchTasks.set(taskId, {
      status: 'processing',
      progress: 0,
      total: items.length,
    });

    // 保存 items 到临时文件
    const tempDir = path.join(__dirname, '../../../temp');
    if (!fs.existsSync(tempDir)) {
      fs.mkdirSync(tempDir, { recursive: true });
    }
    const tempFile = path.join(tempDir, `batch_${taskId}.json`);
    fs.writeFileSync(tempFile, JSON.stringify(items, null, 2), 'utf-8');

    // 异步处理批量任务
    const rulesPath = process.env.DRG_RULES_PATH ||
      path.join(__dirname, '../../../../data/drg_rules_sample.yaml');

    const args: string[] = [
      '-m', 'dr_g_causal.cli',
      '--batch', tempFile,
      '--json',
      '--rules', rulesPath,
    ];

    runPythonBatchCommand(args)
      .then((output) => {
        try {
          const rawResult = JSON.parse(output);
          // 规范化结果格式
          const results = normalizeBatchResults(rawResult, items);
          const riskDistribution = calculateRiskDistribution(results);
          const averageScore = calculateAverageScore(results);

          batchTasks.set(taskId, {
            status: 'completed',
            progress: items.length,
            total: items.length,
            result: {
              results,
              risk_distribution: riskDistribution,
              average_score: averageScore,
            },
          });

          // 清理临时文件
          try {
            fs.unlinkSync(tempFile);
          } catch {
            // ignore cleanup error
          }
        } catch {
          batchTasks.set(taskId, {
            status: 'failed',
            progress: 0,
            total: items.length,
            error: 'Failed to parse result',
          });
        }
      })
      .catch((e) => {
        batchTasks.set(taskId, {
          status: 'failed',
          progress: 0,
          total: items.length,
          error: (e as Error).message,
        });
        // 清理临时文件
        try {
          fs.unlinkSync(tempFile);
        } catch {
          // ignore cleanup error
        }
      });

    res.status(202).json({
      task_id: taskId,
      status: 'pending',
      message: 'Batch task has been queued',
    });
  } catch (e) {
    res.status(500).json({
      error: 'Internal Error',
      code: 'SERVER_ERROR',
      details: { message: (e as Error).message },
    });
  }
});

/**
 * 规范化批量处理结果
 */
function normalizeBatchResults(
  rawResult: unknown,
  items: Array<{ original_codes?: string; modified_codes?: string; record_id?: string; age?: number; gender?: string }>
): Array<{
  record_id: string;
  original_codes: string;
  modified_codes: string;
  risk_score: { score: number; level: string; explanation?: string } | null;
  error: string;
}> {
  // 如果已经是正确格式的数组，直接返回
  if (Array.isArray(rawResult)) {
    return rawResult.map((item, idx) => ({
      record_id: (item as { record_id?: string }).record_id || items[idx]?.record_id || `R${idx}`,
      original_codes: (item as { original_codes?: string }).original_codes || items[idx]?.original_codes || '',
      modified_codes: (item as { modified_codes?: string }).modified_codes || items[idx]?.modified_codes || '',
      risk_score: (item as { risk_score?: { score: number; level: string; explanation?: string } }).risk_score || null,
      error: (item as { error?: string }).error || '',
    }));
  }

  // 如果是对象且包含 results 数组
  const resultObj = rawResult as { results?: unknown[] };
  if (resultObj?.results && Array.isArray(resultObj.results)) {
    return normalizeBatchResults(resultObj.results, items);
  }

  // 返回空结果（表示处理失败或格式错误）
  return items.map((item, idx) => ({
    record_id: item.record_id || `R${idx}`,
    original_codes: item.original_codes || '',
    modified_codes: item.modified_codes || '',
    risk_score: null,
    error: 'Failed to process',
  }));
}

/**
 * 计算风险分布
 */
function calculateRiskDistribution(
  results: Array<{ risk_score: { score: number; level: string } | null; error: string }>
): { high: number; medium: number; low: number } {
  const dist = { high: 0, medium: 0, low: 0 };
  for (const r of results) {
    if (r.error) continue;
    const level = r.risk_score?.level?.toUpperCase();
    if (level === 'HIGH') dist.high++;
    else if (level === 'MEDIUM') dist.medium++;
    else if (level === 'LOW') dist.low++;
  }
  return dist;
}

/**
 * 计算平均风险评分
 */
function calculateAverageScore(
  results: Array<{ risk_score: { score: number; level: string } | null; error: string }>
): number {
  const scored = results.filter(r => !r.error && r.risk_score != null);
  if (scored.length === 0) return 0;
  const sum = scored.reduce((acc, r) => acc + (r.risk_score?.score || 0), 0);
  return Math.round((sum / scored.length) * 10) / 10;
}

/**
 * GET /api/batch/status/:taskId - 查询批量任务状态
 */
router.get('/status/:taskId', (req: Request, res: Response) => {
  const taskId = req.params.taskId as string;
  const task = batchTasks.get(taskId);

  if (!task) {
    res.status(404).json({
      error: 'Not Found',
      code: 'TASK_NOT_FOUND',
      details: { message: `Task not found: ${taskId}` },
    });
    return;
  }

  // 返回统一格式，包含 processed（兼容性）和 processed/total 分开
  const resultObj = task.result as {
    results?: unknown[];
    risk_distribution?: { high: number; medium: number; low: number };
    average_score?: number;
  } | undefined;

  res.json({
    task_id: taskId,
    status: task.status,
    processed: task.progress,  // 使用 processed 兼容前端
    total: task.total,
    error: task.error,
    // 完整结果（仅在 completed 时包含）
    ...(task.status === 'completed' && resultObj ? {
      results: resultObj.results,
      risk_distribution: resultObj.risk_distribution,
      average_score: resultObj.average_score,
    } : {}),
  });
});

/**
 * GET /api/batch/result/:taskId - 获取批量任务结果
 */
router.get('/result/:taskId', (req: Request, res: Response) => {
  const taskId = req.params.taskId as string;
  const task = batchTasks.get(taskId);

  if (!task) {
    res.status(404).json({
      error: 'Not Found',
      code: 'TASK_NOT_FOUND',
      details: { message: `Task not found: ${taskId}` },
    });
    return;
  }

  if (task.status !== 'completed') {
    res.status(202).json({
      task_id: taskId,
      status: task.status,
      message: 'Task is not yet completed',
    });
    return;
  }

  res.json(task.result);
});

export default router;
