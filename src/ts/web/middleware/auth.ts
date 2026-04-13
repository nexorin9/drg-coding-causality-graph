/**
 * API Key 鉴权中间件
 */

import { Request, Response, NextFunction } from 'express';

const API_KEY = process.env.API_KEY || 'dev-api-key-change-me';

/**
 * API Key 鉴权中间件
 */
export function authMiddleware(req: Request, res: Response, next: NextFunction): void {
  const requestApiKey = req.headers['x-api-key'] as string | undefined;

  if (!requestApiKey) {
    res.status(401).json({
      error: 'Unauthorized',
      code: 'MISSING_API_KEY',
      details: { message: 'X-API-Key header is required' },
    });
    return;
  }

  if (requestApiKey !== API_KEY) {
    res.status(403).json({
      error: 'Forbidden',
      code: 'INVALID_API_KEY',
      details: { message: 'Invalid API key' },
    });
    return;
  }

  next();
}
