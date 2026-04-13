/**
 * DRG编码因果图谱 - TypeScript Web API 服务
 *
 * Express.js REST API 服务，提供 DRG 编码查询、批量处理和科室风险看板接口。
 */

import express, { Request, Response, NextFunction } from 'express';
import * as path from 'path';
import * as fs from 'fs';
import { fileURLToPath } from 'url';
import { config } from 'dotenv';
import { corsMiddleware } from './middleware/cors.js';
import { authMiddleware } from './middleware/auth.js';
import queryRouter from './routes/query.js';
import batchRouter from './routes/batch.js';
import deptsRouter from './routes/depts.js';

// ESM 下 __dirname 等效实现
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// 加载环境变量 (.env 文件)
const envPath = path.join(__dirname, '../../.env');
if (fs.existsSync(envPath)) {
  config({ path: envPath });
}

// 额外加载 .env.local（本地覆盖，优先级高于 .env）
const envLocalPath = path.join(__dirname, '../../.env.local');
if (fs.existsSync(envLocalPath)) {
  config({ path: envLocalPath });
}

// 额外加载 .env.production（生产环境，优先级最高）
if (process.env.NODE_ENV === 'production') {
  const envProdPath = path.join(__dirname, '../../.env.production');
  if (fs.existsSync(envProdPath)) {
    config({ path: envProdPath });
  }
}

// 创建 Express 应用
const app = express();

// 配置
const PORT = parseInt(process.env.PORT || '3000', 10);
const STATIC_DIR = path.join(__dirname, 'public');

// 中间件配置
app.use(corsMiddleware);
app.use(express.json());
app.use(express.urlencoded({ extended: true }));

// 健康检查端点（无需鉴权）
app.get('/api/health', (_req: Request, res: Response) => {
  res.json({
    status: 'healthy',
    timestamp: new Date().toISOString(),
    version: '0.1.0',
    service: 'DRG-Causal-Web-API',
  });
});

// API 路由（需要鉴权）
app.use('/api/query', authMiddleware, queryRouter);
app.use('/api/batch', authMiddleware, batchRouter);
app.use('/api/depts', authMiddleware, deptsRouter);

// 静态文件服务（提供 Web UI）
app.use(express.static(STATIC_DIR));

// SPA 路由支持 - 所有未匹配的路由返回 index.html
app.get('*', (req: Request, res: Response) => {
  const indexPath = path.join(STATIC_DIR, 'index.html');
  if (fs.existsSync(indexPath)) {
    res.sendFile(indexPath);
  } else {
    res.status(200).send(`
      <!DOCTYPE html>
      <html lang="zh-CN">
      <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>DRG编码因果图谱 - Web API</title>
        <style>
          body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 800px; margin: 50px auto; padding: 20px; }
          h1 { color: #333; }
          code { background: #f5f5f5; padding: 2px 6px; border-radius: 3px; }
          pre { background: #f5f5f5; padding: 15px; border-radius: 5px; overflow-x: auto; }
          .endpoint { margin: 20px 0; padding: 15px; border: 1px solid #ddd; border-radius: 5px; }
          .method { display: inline-block; padding: 3px 8px; border-radius: 3px; font-weight: bold; }
          .get { background: #61affe; color: white; }
          .post { background: #49cc90; color: white; }
        </style>
      </head>
      <body>
        <h1>DRG编码因果图谱 - Web API</h1>
        <p>版本: 0.1.0 | 状态: 运行中</p>

        <h2>API 端点</h2>

        <div class="endpoint">
          <span class="method get">GET</span> <code>/api/health</code>
          <p>健康检查（无需鉴权）</p>
        </div>

        <div class="endpoint">
          <span class="method get">GET</span> <code>/api/query?original=&modified=&age=&gender=</code>
          <p>单编码对查询（需要 X-API-Key header）</p>
        </div>

        <div class="endpoint">
          <span class="method post">POST</span> <code>/api/query</code>
          <p>单编码对查询（请求体：<code>{"original": "", "modified": ""}</code>）</p>
        </div>

        <div class="endpoint">
          <span class="method post">POST</span> <code>/api/batch</code>
          <p>批量处理（请求体：<code>{"file_path": ""}</code>）</p>
        </div>

        <div class="endpoint">
          <span class="method get">GET</span> <code>/api/batch/status/:taskId</code>
          <p>查询批量任务状态</p>
        </div>

        <div class="endpoint">
          <span class="method get">GET</span> <code>/api/depts</code>
          <p>科室风险看板数据</p>
        </div>

        <h2>示例请求</h2>
        <pre>curl -H "X-API-Key: dev-api-key-change-me" \\
     "http://localhost:${PORT}/api/query?original=J18.9,I10&modified=J18.8,I10"</pre>

        <h2>认证</h2>
        <p>使用 <code>X-API-Key</code> header 进行认证。默认开发环境密钥：<code>dev-api-key-change-me</code></p>
        <p>可通过设置环境变量 <code>API_KEY</code> 修改。</p>
      </body>
      </html>
    `);
  }
});

// 统一错误响应格式接口
interface UnifiedErrorResponse {
  error: string;
  code: string;
  details: {
    type?: string;
    field?: string;
    suggestion?: string;
  };
}

/**
 * 创建统一格式的错误响应
 */
function createUnifiedErrorResponse(
  error: string,
  code: string,
  details: UnifiedErrorResponse['details'] = {}
): UnifiedErrorResponse {
  return { error, code, details };
}

/**
 * 判断错误是否可重试
 */
function isRetriableError(error: Error): boolean {
  const message = error.message.toLowerCase();
  return (
    message.includes('timeout') ||
    message.includes('econnrefused') ||
    message.includes('connection refused') ||
    message.includes('etimedout') ||
    message.includes('network')
  );
}

// 错误处理中间件
app.use((err: Error, _req: Request, res: Response, _next: NextFunction) => {
  console.error('Unhandled error:', err);

  const errorMessage = process.env.NODE_ENV === 'production'
    ? 'An unexpected error occurred'
    : err.message;

  const errorType = err.constructor.name;
  const isRetriable = isRetriableError(err);

  res.status(500).json(
    createUnifiedErrorResponse(
      errorMessage,
      'UNHANDLED_ERROR',
      {
        type: errorType,
        suggestion: isRetriable
          ? '请稍后重试，或检查网络连接'
          : '请联系管理员或查看服务器日志',
      }
    )
  );
});

// 启动服务器
app.listen(PORT, () => {
  console.log(`
╔════════════════════════════════════════════════════════════╗
║     DRG编码因果图谱 - Web API 服务                         ║
╠════════════════════════════════════════════════════════════╣
║  服务地址: http://localhost:${PORT.toString().padEnd(29)}║
║  API端点: /api/query, /api/batch, /api/depts              ║
║  健康检查: /api/health                                    ║
║  静态文件: ${STATIC_DIR.padEnd(41)}║
╚════════════════════════════════════════════════════════════╝
  `);
});

export default app;
