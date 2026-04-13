/**
 * DRG编码因果图谱 CLI 测试
 */

import { loadConfig, parsePythonOutput, CliResult, QueryResult } from '../src/ts/cli/index';

describe('CLI Config', () => {
  test('loadConfig returns default config when no config file exists', () => {
    const config = loadConfig();
    expect(config).toHaveProperty('DRG_RULES_PATH');
    expect(config).toHaveProperty('LOG_LEVEL');
    expect(config).toHaveProperty('PYTHON_CMD');
    expect(typeof config.DRG_RULES_PATH).toBe('string');
    expect(typeof config.LOG_LEVEL).toBe('string');
    expect(typeof config.PYTHON_CMD).toBe('string');
  });

  test('loadConfig includes PYTHON_CMD in the config', () => {
    const config = loadConfig();
    expect(config.PYTHON_CMD).toBeDefined();
  });
});

describe('parsePythonOutput', () => {
  test('parses valid JSON output', () => {
    const jsonStr = JSON.stringify({
      original_codes: 'J18.9',
      modified_codes: 'J18.8',
      change_detected: true,
      change_type: 'modified',
      risk_score: {
        score: 7.5,
        level: 'HIGH',
        leverage_codes: [],
        historical_prob: 0.65,
        adverse_drg_change: true,
      },
      leverage_codes: [],
    });

    const result = parsePythonOutput(jsonStr);
    expect(result.success).toBe(true);
    expect(result.data).toBeDefined();
    if (result.data && 'original_codes' in result.data) {
      expect(result.data.original_codes).toBe('J18.9');
    }
  });

  test('returns error for invalid JSON', () => {
    const invalidJson = '{ invalid json }';
    const result = parsePythonOutput(invalidJson);
    expect(result.success).toBe(false);
    expect(result.error).toBeDefined();
  });

  test('handles empty string', () => {
    const result = parsePythonOutput('');
    expect(result.success).toBe(false);
    expect(result.error).toContain('JSON 解析失败');
  });
});

describe('QueryResult structure', () => {
  test('validates QueryResult interface structure', () => {
    const sampleResult: QueryResult = {
      original_codes: 'J18.9;I10',
      modified_codes: 'J18.8;I10',
      change_detected: true,
      change_type: 'modified',
      risk_score: {
        score: 7.5,
        level: 'HIGH',
        leverage_codes: [
          {
            code: 'J18.8',
            code_type: 'diagnosis',
            change_type: 'modified',
            description: '其他肺炎',
          },
        ],
        historical_prob: 0.65,
        adverse_drg_change: true,
        explanation: '主要诊断从 J18.9 变为 J18.8，可能导致 DRG 分组发生变化',
      },
      leverage_codes: [
        {
          code: 'J18.8',
          code_type: 'diagnosis',
          change_type: 'modified',
          description: '其他肺炎',
        },
      ],
    };

    expect(sampleResult.original_codes).toBe('J18.9;I10');
    expect(sampleResult.change_detected).toBe(true);
    expect(sampleResult.risk_score.level).toBe('HIGH');
    expect(sampleResult.risk_score.score).toBe(7.5);
    expect(sampleResult.leverage_codes.length).toBe(1);
  });
});