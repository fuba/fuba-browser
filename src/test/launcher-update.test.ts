// SPDX-License-Identifier: MIT
import { spawnSync } from 'node:child_process';
import { expect, it } from 'vitest';

it('leaves the running container alone if the pull fails', () => {
  const result = spawnSync('bash', ['-c', `
    source "$LAUNCHER_PATH"
    container_running() { return 0; }
    docker() { echo "$1"; return 1; }
    update_container -n sample
  `], {
    env: { ...process.env, FBB_SOURCE_ONLY: 'true', LAUNCHER_PATH: new URL('../../fuba-browser.sh', import.meta.url).pathname },
    encoding: 'utf8',
  });
  expect(result.status).not.toBe(0);
  expect(result.stdout).toContain('pull');
  expect(result.stdout).not.toMatch(/stopping|removing/i);
});
