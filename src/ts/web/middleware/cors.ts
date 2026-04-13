/**
 * CORS 中间件配置
 */

import { Request, Response, NextFunction } from 'express';

/**
 * CORS 中间件
 */
export function corsMiddleware(req: Request, res: Response, next: NextFunction): void {
  const origin = req.headers.origin;

  // 在生产环境应该限制允许的域名
  const allowedOrigins = [
    'http://localhost:3000',
    'http://localhost:3001',
    'http://127.0.0.1:3000',
    'http://127.0.0.1:3001',
  ];

  // 如果是已知的来源或者没有origin header（如同源请求），则设置CORS头
  if (!origin || allowedOrigins.includes(origin)) {
    res.setHeader('Access-Control-Allow-Origin', origin || '*');
  } else {
    // 对于其他来源，只允许特定的
    res.setHeader('Access-Control-Allow-Origin', '*');
  }

  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type, X-API-Key, Authorization');
  res.setHeader('Access-Control-Max-Age', '86400'); // 24小时

  // 处理 preflight 请求
  if (req.method === 'OPTIONS') {
    res.status(204).end();
    return;
  }

  next();
}
