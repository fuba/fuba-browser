// SPDX-License-Identifier: MIT
import { describe, it, expect } from 'vitest';
import express from 'express';
import request from 'supertest';
import { updateGate } from '../server/update-gate.js';

describe('update gate', () => {
  it('rejects new work during maintenance and restores access on release', async () => {
    let held = false;
    let now = 0;
    const gate = updateGate(() => held, () => now);
    const app = express().use(gate.middleware);
    app.get('/health', (_req, res) => res.sendStatus(200));
    app.use((_req, res) => res.sendStatus(200));
    expect(gate.idle()).toBe(true);
    await request(app).post('/api/navigate').expect(200);
    expect(gate.idle()).toBe(false);
    now += 61000;
    held = true;
    await request(app).get('/health').expect(200);
    await request(app).head('/health').expect(200);
    for (const path of ['/mcp', '/api/reset', '/web-vnc']) {
      await request(app).post(path).expect(503);
    }
    expect(gate.idle()).toBe(true);
    held = false;
    await request(app).post('/api/reset').expect(200);
  });

  it('keeps long-running work busy beyond the quiet period', async () => {
    let now = 0;
    const gate = updateGate(() => false, () => now);
    const app = express().use(gate.middleware);
    app.get('/', (_req, res) => {
      now += 120000;
      res.json({ idle: gate.idle() });
    });
    await request(app).get('/').expect({ idle: false });
    expect(gate.idle()).toBe(false);
  });
});
