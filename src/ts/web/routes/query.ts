/**
 * 查询路由 - /api/query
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

/**
 * 运行 Python 命令并获取输出
 */
function runPythonCommand(args: string[]): Promise<string> {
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
 * 查询请求参数类型
 */
interface QueryRequest {
  original: string;
  modified: string;
  age?: number;
  gender?: string;
}

/**
 * GET /api/query - 单编码对查询
 */
router.get('/', async (req: Request, res: Response) => {
  try {
    const { original, modified, age, gender } = req.query;

    if (!original || !modified) {
      res.status(400).json({
        error: 'Bad Request',
        code: 'MISSING_PARAMS',
        details: { message: 'original and modified query parameters are required' },
      });
      return;
    }

    const rulesPath = process.env.DRG_RULES_PATH ||
      path.join(__dirname, '../../../../data/drg_rules_sample.yaml');

    const args: string[] = [
      '-m', 'dr_g_causal.cli',
      '--original', original as string,
      '--modified', modified as string,
      '--json',
      '--rules', rulesPath,
    ];

    if (age) args.push('--age', String(age));
    if (gender) args.push('--gender', gender as string);

    const output = await runPythonCommand(args);

    try {
      const result = JSON.parse(output);
      res.json(result);
    } catch {
      res.status(500).json({
        error: 'Internal Error',
        code: 'JSON_PARSE_ERROR',
        details: { message: 'Failed to parse Python output', raw: output.substring(0, 500) },
      });
    }
  } catch (e) {
    res.status(500).json({
      error: 'Internal Error',
      code: 'PYTHON_ERROR',
      details: { message: (e as Error).message },
    });
  }
});

/**
 * POST /api/query - 单编码对查询（支持请求体）
 */
router.post('/', async (req: Request, res: Response) => {
  try {
    const { original, modified, age, gender } = req.body as QueryRequest;

    if (!original || !modified) {
      res.status(400).json({
        error: 'Bad Request',
        code: 'MISSING_PARAMS',
        details: { message: 'original and modified are required in request body' },
      });
      return;
    }

    const rulesPath = process.env.DRG_RULES_PATH ||
      path.join(__dirname, '../../../../data/drg_rules_sample.yaml');

    const args: string[] = [
      '-m', 'dr_g_causal.cli',
      '--original', original,
      '--modified', modified,
      '--json',
      '--rules', rulesPath,
    ];

    if (age) args.push('--age', String(age));
    if (gender) args.push('--gender', gender);

    const output = await runPythonCommand(args);

    try {
      const result = JSON.parse(output);
      res.json(result);
    } catch {
      res.status(500).json({
        error: 'Internal Error',
        code: 'JSON_PARSE_ERROR',
        details: { message: 'Failed to parse Python output', raw: output.substring(0, 500) },
      });
    }
  } catch (e) {
    res.status(500).json({
      error: 'Internal Error',
      code: 'PYTHON_ERROR',
      details: { message: (e as Error).message },
    });
  }
});

export default router;
