#!/usr/bin/env node

/**
 * DRG编码因果图谱 - TypeScript CLI 批量处理模块
 *
 * 支持带进度条的批量处理，并发控制，task_id 查询。
 */

import * as fs from 'fs';
import * as path from 'path';
import { spawn } from 'child_process';

export interface BatchProgress {
  current: number;
  total: number;
  percentage: number;
  recordId: string;
}

export interface BatchStatus {
  task_id: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  total: number;
  processed: number;
  progress: number;
  results?: unknown[];
  risk_distribution?: Record<string, number>;
  average_score?: number;
  error?: string;
}

/**
 * 进度条渲染器（简单 ANSI 进度条，无需外部依赖）
 */
export class ProgressBar {
  private total: number;
  private current: number = 0;
  private barWidth: number = 40;
  private startTime: number;

  constructor(total: number) {
    this.total = total;
    this.startTime = Date.now();
  }

  update(current: number): void {
    this.current = current;
    this.render();
  }

  private render(): void {
    const percentage = this.total > 0 ? Math.round((this.current / this.total) * 100) : 0;
    const filled = Math.round((this.barWidth * this.current) / this.total);
    const empty = this.barWidth - filled;
    const elapsed = Math.round((Date.now() - this.startTime) / 1000);

    const bar = '█'.repeat(filled) + '░'.repeat(empty);
    const percentStr = `${percentage}%`;
    const countStr = `${this.current}/${this.total}`;
    const timeStr = `${elapsed}s`;

    // \r 回到行首覆盖绘制
    process.stdout.write(
      `\r[\x1b[36m${bar}\x1b[0m] ${percentStr} ${countStr} ${timeStr}`
    );

    if (this.current >= this.total) {
      process.stdout.write('\n');
    }
  }

  clear(): void {
    process.stdout.write('\r' + ' '.repeat(80) + '\r');
  }
}

/**
 * 解析批量文件（JSON 或 CSV）
 */
export function parseBatchFile(filePath: string): Array<{
  original_codes: string;
  modified_codes: string;
  age?: number;
  gender?: string;
  record_id?: string;
}> {
  const ext = path.extname(filePath).toLowerCase();
  const content = fs.readFileSync(filePath, 'utf-8');

  if (ext === '.json') {
    const data = JSON.parse(content);
    if (Array.isArray(data)) {
      return data.map((item, idx) => ({
        original_codes: item.original_codes || item.original || '',
        modified_codes: item.modified_codes || item.modified || '',
        age: item.age,
        gender: item.gender,
        record_id: item.record_id || item.id || `IDX${idx}`,
      }));
    }
    throw new Error('JSON 文件必须包含数组格式的批量数据');
  }

  if (ext === '.csv') {
    const lines = content.trim().split('\n');
    if (lines.length < 2) {
      throw new Error('CSV 文件至少需要包含表头和一行数据');
    }
    const header = lines[0].split(',').map(h => h.trim().toLowerCase());
    const origIdx = header.findIndex(h => h.includes('original'));
    const modIdx = header.findIndex(h => h.includes('modified'));
    const ageIdx = header.findIndex(h => h === 'age');
    const genderIdx = header.findIndex(h => h === 'gender');
    const idIdx = header.findIndex(h => h.includes('record') || h.includes('id'));

    if (origIdx === -1 || modIdx === -1) {
      throw new Error('CSV 必须包含 original_codes 和 modified_codes 列');
    }

    const results = [];
    for (let i = 1; i < lines.length; i++) {
      const cols = lines[i].split(',').map(c => c.trim());
      results.push({
        original_codes: cols[origIdx] || '',
        modified_codes: cols[modIdx] || '',
        age: ageIdx !== -1 ? parseInt(cols[ageIdx]) || 0 : undefined,
        gender: genderIdx !== -1 ? cols[genderIdx] : undefined,
        record_id: idIdx !== -1 ? cols[idIdx] : `IDX${i - 1}`,
      });
    }
    return results;
  }

  throw new Error(`不支持的文件格式: ${ext}，仅支持 .json 和 .csv`);
}

/**
 * 运行批量处理（同步模式，带进度条）
 */
export async function runBatchWithProgress(
  filePath: string,
  pythonCmd: string,
  rulesPath: string,
  concurrency: number = 5
): Promise<void> {
  const items = parseBatchFile(filePath);
  const total = items.length;
  const progress = new ProgressBar(total);

  // 分批处理，每批并发数受 concurrency 控制
  const results: unknown[] = [];
  let processed = 0;

  for (let i = 0; i < items.length; i += concurrency) {
    const batch = items.slice(i, i + concurrency);
    const promises = batch.map((item) =>
      runSingleQuery(pythonCmd, item.original_codes, item.modified_codes, rulesPath, item.age, item.gender)
        .then((result) => {
          processed++;
          progress.update(processed);
          return { record_id: item.record_id, result, error: null };
        })
        .catch((err) => {
          processed++;
          progress.update(processed);
          return { record_id: item.record_id, result: null, error: err.message };
        })
    );

    const batchResults = await Promise.all(promises);
    results.push(...batchResults);
  }

  // 汇总统计
  const highCount = results.filter(r => {
    const score = (r as { result?: { risk_score?: { level?: string } } }).result?.risk_score?.level;
    return score === 'HIGH';
  }).length;
  const mediumCount = results.filter(r => {
    const score = (r as { result?: { risk_score?: { level?: string } } }).result?.risk_score?.level;
    return score === 'MEDIUM';
  }).length;
  const lowCount = results.filter(r => {
    const score = (r as { result?: { risk_score?: { level?: string } } }).result?.risk_score?.level;
    return score === 'LOW';
  }).length;

  console.log('\n========== 批量处理完成 ==========');
  console.log(`总记录数: ${total}`);
  console.log(`\x1b[31m高风险: ${highCount}\x1b[0m`);
  console.log(`\x1b[33m中风险: ${mediumCount}\x1b[0m`);
  console.log(`\x1b[32m低风险: ${lowCount}\x1b[0m`);
  console.log('==================================\n');
}

/**
 * 运行单个查询（通过 Python 子进程）
 */
function runSingleQuery(
  pythonCmd: string,
  originalCodes: string,
  modifiedCodes: string,
  rulesPath: string,
  age?: number,
  gender?: string
): Promise<unknown> {
  return new Promise((resolve, reject) => {
    const args = [
      '-m', 'dr_g_causal.cli',
      '--original', originalCodes,
      '--modified', modifiedCodes,
      '--json',
      '--rules', rulesPath,
    ];
    if (age !== undefined) args.push('--age', String(age));
    if (gender) args.push('--gender', gender);

    const proc = spawn(pythonCmd, args, {
      stdio: ['pipe', 'pipe', 'pipe'],
      shell: true,
    });

    let stdout = '';
    let stderr = '';

    proc.stdout.on('data', (data) => { stdout += data.toString(); });
    proc.stderr.on('data', (data) => { stderr += data.toString(); });

    proc.on('close', (code) => {
      if (code !== 0 && stderr) {
        reject(new Error(stderr));
      } else {
        try {
          resolve(JSON.parse(stdout));
        } catch {
          reject(new Error(`JSON 解析失败: ${stdout.substring(0, 200)}`));
        }
      }
    });

    proc.on('error', reject);
  });
}

/**
 * 查询异步任务状态
 */
export async function queryTaskStatus(
  apiUrl: string,
  taskId: string,
  apiKey?: string
): Promise<BatchStatus> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };
  if (apiKey) {
    headers['X-API-Key'] = apiKey;
  }

  const response = await fetch(`${apiUrl}/api/batch/status/${taskId}`, { headers });
  if (!response.ok) {
    const err = await response.json().catch(() => ({ detail: response.statusText })) as { detail?: string };
    throw new Error(err.detail || `HTTP ${response.status}`);
  }
  return response.json() as Promise<BatchStatus>;
}

/**
 * 轮询任务状态直到完成
 */
export async function pollTaskStatus(
  apiUrl: string,
  taskId: string,
  apiKey?: string,
  intervalMs: number = 1000,
  onProgress?: (status: BatchStatus) => void
): Promise<BatchStatus> {
  while (true) {
    const status = await queryTaskStatus(apiUrl, taskId, apiKey);
    if (onProgress) onProgress(status);

    if (status.status === 'completed' || status.status === 'failed') {
      return status;
    }

    // 等待后再次查询
    await new Promise(resolve => setTimeout(resolve, intervalMs));
  }
}