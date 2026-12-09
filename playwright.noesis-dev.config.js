import { defineConfig } from '@playwright/test';
import { existsSync } from 'node:fs';
const localPython = process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python';
const python = process.env.EDUGAME_TEST_PYTHON || (existsSync(localPython) ? localPython : 'python');
const env = { EDUGAME_MODE: 'offline', EDUGAME_DEMO: '0', EDUGAME_SERVICE_FACTORY: '',
  EDUGAME_DATA_DIR: '.local/noesis-dev-browser-source' };
export default defineConfig({
  testDir: './tests/browser',
  testMatch: '**/noesis-dev.spec.js',
  timeout: 60000,
  workers: 1,
  reporter: 'list',
  outputDir: 'artifacts/noesis-dev-browser',
  use: { baseURL: 'http://127.0.0.1:5194', headless: true,
    channel: process.platform === 'win32' ? 'msedge' : undefined,
    viewport: { width: 1360, height: 900 }, screenshot: 'only-on-failure', trace: 'retain-on-failure' },
  webServer: [
    { command: `"${python}" tests/serve_noesis_dev_fixture.py`, env: { ...env, EDUGAME_NOESIS_DEV: '0' },
      url: 'http://127.0.0.1:5193/health', reuseExistingServer: false, timeout: 30000 },
    { command: `"${python}" -m uvicorn backend.main:app --host 127.0.0.1 --port 5194`,
      env: { ...env, EDUGAME_NOESIS_DEV: '1', EDUGAME_NOESIS_DEV_SOURCE_DIR: env.EDUGAME_DATA_DIR,
        EDUGAME_NOESIS_DEV_DATA_DIR: '.local/noesis-dev-browser' },
      url: 'http://127.0.0.1:5194/health', reuseExistingServer: false, timeout: 30000 },
  ],
});
