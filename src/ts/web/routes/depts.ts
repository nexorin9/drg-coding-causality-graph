/**
 * 科室风险看板路由 - /api/depts
 */

import { Router, Request, Response } from 'express';

const router = Router();

/**
 * 模拟科室风险数据
 * 实际项目中应从 Python 引擎获取真实数据
 */
function generateMockDeptData(): Record<string, {
  dept_name: string;
  high_risk_count: number;
  medium_risk_count: number;
  low_risk_count: number;
  average_risk_score: number;
  top_leverage_codes: Array<{ code: string; count: number; risk_level: string }>;
}> {
  const depts = [
    { id: 'Surgery1', name: '外科一病区' },
    { id: 'Surgery2', name: '外科二病区' },
    { id: 'Internal1', name: '内科一病区' },
    { id: 'Internal2', name: '内科二病区' },
    { id: 'ICU', name: '重症医学科' },
    { id: 'Emergency', name: '急诊科' },
    { id: 'Oncology', name: '肿瘤科' },
    { id: 'Pediatrics', name: '儿科' },
    { id: 'Cardiology', name: '心内科' },
    { id: 'Neurology', name: '神经内科' },
  ];

  const result: Record<string, unknown> = {};

  for (const dept of depts) {
    const highCount = Math.floor(Math.random() * 20);
    const mediumCount = Math.floor(Math.random() * 30);
    const lowCount = Math.floor(Math.random() * 50);

    result[dept.id] = {
      dept_name: dept.name,
      high_risk_count: highCount,
      medium_risk_count: mediumCount,
      low_risk_count: lowCount,
      average_risk_score: Math.round((Math.random() * 5 + 3) * 10) / 10,
      top_leverage_codes: [
        { code: `I10${Math.floor(Math.random() * 900 + 100)}`, count: Math.floor(Math.random() * 15 + 1), risk_level: 'HIGH' },
        { code: `J18${Math.floor(Math.random() * 90 + 10)}`, count: Math.floor(Math.random() * 10 + 1), risk_level: 'MEDIUM' },
        { code: `E11${Math.floor(Math.random() * 90 + 10)}`, count: Math.floor(Math.random() * 8 + 1), risk_level: 'LOW' },
      ],
    };
  }

  return result as ReturnType<typeof generateMockDeptData>;
}

/**
 * GET /api/depts - 获取科室风险统计
 */
router.get('/', (req: Request, res: Response) => {
  try {
    const data = generateMockDeptData();

    // 计算汇总统计
    const summary = {
      total_depts: Object.keys(data).length,
      total_high_risk: Object.values(data).reduce((sum, d) => sum + d.high_risk_count, 0),
      total_medium_risk: Object.values(data).reduce((sum, d) => sum + d.medium_risk_count, 0),
      total_low_risk: Object.values(data).reduce((sum, d) => sum + d.low_risk_count, 0),
      overall_average_score: Math.round(
        Object.values(data).reduce((sum, d) => sum + d.average_risk_score, 0) /
        Object.keys(data).length * 10
      ) / 10,
    };

    res.json({
      depts: data,
      summary,
      generated_at: new Date().toISOString(),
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
 * GET /api/depts/:deptId - 获取单个科室详细信息
 */
router.get('/:deptId', (req: Request, res: Response) => {
  try {
    const deptId = req.params.deptId as string;
    const data = generateMockDeptData();

    if (!data[deptId]) {
      res.status(404).json({
        error: 'Not Found',
        code: 'DEPT_NOT_FOUND',
        details: { message: `Department not found: ${deptId}` },
      });
      return;
    }

    res.json({
      dept_id: deptId,
      ...data[deptId],
    });
  } catch (e) {
    res.status(500).json({
      error: 'Internal Error',
      code: 'SERVER_ERROR',
      details: { message: (e as Error).message },
    });
  }
});

export default router;
