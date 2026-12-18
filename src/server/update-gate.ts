// SPDX-License-Identifier: MIT
import type { RequestHandler } from 'express';

// Health probes must keep working during the cutover. A disconnected
// request can still be running, so only a finished response releases it.
export function updateGate(held: () => boolean, now = Date.now) {
  let active = 0;
  let lastFinished = -Infinity;
  const middleware: RequestHandler = (req, res, next) => {
    if ((req.method === 'GET' || req.method === 'HEAD') && req.path === '/health') return next();
    if (held()) {
      res.set('Retry-After', '5').status(503).json({ success: false, error: 'Update in progress' });
      return;
    }
    active++;
    res.once('finish', () => {
      lastFinished = now();
      active--;
    });
    next();
  };
  return { middleware, idle: () => active === 0 && now() - lastFinished >= 60000 };
}
