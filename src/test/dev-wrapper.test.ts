import { spawnSync } from 'node:child_process';
import { chmodSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, describe, expect, it } from 'vitest';

const wrapper = new URL('../../scripts/dev.sh', import.meta.url).pathname;
const repoRoot = new URL('../../', import.meta.url).pathname.replace(/\/$/, '');

const stubDirs: string[] = [];

// Build a PATH whose `docker` records how it was called and whose `id` reports a chosen user.
function stubPath(uid: string, gid: string): string {
  const dir = mkdtempSync(join(tmpdir(), 'fuba-dev-wrapper-'));
  stubDirs.push(dir);
  writeFileSync(join(dir, 'docker'), '#!/bin/sh\nprintf "%s|%s:%s|%s" "$PWD" "$HOST_UID" "$HOST_GID" "$*"\n');
  writeFileSync(join(dir, 'id'), `#!/bin/sh\ncase "$1" in -u) echo ${uid};; -g) echo ${gid};; esac\n`);
  chmodSync(join(dir, 'docker'), 0o755);
  chmodSync(join(dir, 'id'), 0o755);
  return `${dir}:${process.env.PATH ?? ''}`;
}

function runWrapper(args: string[], uid: string, gid: string, extraEnv: Record<string, string> = {}) {
  const env: NodeJS.ProcessEnv = { ...process.env, PATH: stubPath(uid, gid), ...extraEnv };
  delete env.HOST_UID;
  delete env.HOST_GID;
  if (!('SUDO_UID' in extraEnv)) {
    delete env.SUDO_UID;
    delete env.SUDO_GID;
  }
  return spawnSync('bash', [wrapper, ...args], { cwd: tmpdir(), env, encoding: 'utf8' });
}

afterEach(() => {
  for (const dir of stubDirs.splice(0)) rmSync(dir, { recursive: true, force: true });
});

describe('scripts/dev.sh', () => {
  it('runs the dev service from the repository root as the invoking user', () => {
    const result = runWrapper(['npm', 'test'], '1000', '1000');

    expect(result.status).toBe(0);
    expect(result.stdout).toBe(`${repoRoot}|1000:1000|compose --profile dev run --build --quiet-build --rm dev npm test`);
  });

  it('opens a shell when no command is given', () => {
    const result = runWrapper([], '1234', '2345');

    expect(result.status).toBe(0);
    expect(result.stdout).toBe(`${repoRoot}|1234:2345|compose --profile dev run --build --quiet-build --rm dev bash`);
  });

  it('maps a sudo invocation back to the original user', () => {
    const result = runWrapper(['npm', 'ci'], '0', '0', { SUDO_UID: '1001', SUDO_GID: '1002' });

    expect(result.status).toBe(0);
    expect(result.stdout).toBe(`${repoRoot}|1001:1002|compose --profile dev run --build --quiet-build --rm dev npm ci`);
  });

  it('refuses to run as root, which would leave root-owned files in the checkout', () => {
    const result = runWrapper(['npm', 'ci'], '0', '0');

    expect(result.status).not.toBe(0);
    expect(result.stdout).toBe('');
    expect(result.stderr).toContain('refusing to run as root');
  });

  it.each([
    ['00', '1000'],
    [' 0', '1000'],
    ['0:0', '1000'],
    ['abc', '1000'],
    ['1001', '0'],
  ])('rejects a sudo uid/gid of %j:%j that could map to root', (sudoUid, sudoGid) => {
    const result = runWrapper(['npm', 'ci'], '0', '0', { SUDO_UID: sudoUid, SUDO_GID: sudoGid });

    expect(result.status).not.toBe(0);
    expect(result.stdout).toBe('');
    expect(result.stderr).toContain('refusing to run as root');
  });
});
