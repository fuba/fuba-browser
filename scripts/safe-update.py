#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Roll out a trusted local fuba-browser image to explicitly named idle containers."""
import argparse
import http.client
import io
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import tarfile
import time

SOCKET = '/var/run/docker.sock'
MARKER = '/home/app/.fuba-update'
PROBE = r"""
const fs = require('node:fs');
async function get(path) {
  const res = await fetch('http://127.0.0.1:39000'+path, {
    headers: {'X-Fuba-Probe':'update'}, signal: AbortSignal.timeout(4000)
  });
  if (!res.ok) throw Error();
  return [res.headers.get('X-Fuba-Update'), await res.json()];
}
async function probe() {
  if (require('/app/package.json').name !== 'fuba-browser') throw Error();
  const [gate, health] = await get('/health');
  if (health.status !== 'ok' || health.application !== 'ok') throw Error();
  const listeners = new Set();
  for (const file of ['/proc/net/tcp','/proc/net/tcp6']) {
    if (!fs.existsSync(file)) continue;
    for (const line of fs.readFileSync(file,'utf8').trim().split('\n').slice(1)) {
      const [,local,,state] = line.trim().split(/\s+/);
      const port = parseInt(local.split(':')[1],16);
      if (state === '0A') listeners.add(port);
      if (state === '01' && [5900,6080].includes(port)) return 'busy';
    }
  }
  if (!listeners.has(5900) || !listeners.has(6080)) throw Error();
  if (gate) return gate;
  const [,session] = await get('/api/session');
  const [,downloads] = await get('/api/download');
  if (session.data.url !== 'about:blank' || session.data.cookiesCount !== 0 ||
      downloads.data.count !== 0) return 'busy';
  return 'legacy';
}
probe().then(console.log).catch(()=>process.exit(1));
"""


class UpdateError(Exception):
    pass


def docker(*args, data=None):
    result = subprocess.run(['docker', '--host', 'unix://' + SOCKET, *args],
                            input=data, capture_output=True, timeout=90)
    if result.returncode:
        # Docker errors may include private environment or command arguments.
        raise UpdateError('Docker operation failed: ' + args[0])
    return result.stdout.decode().strip()


def inspect(ref, kind='container'):
    return json.loads(docker(kind, 'inspect', '--', ref))[0]


class Engine(http.client.HTTPConnection):
    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(SOCKET)


def replacement(old, image):
    host = old['HostConfig']
    config = old['Config']
    networks = old['NetworkSettings']['Networks']
    if (not old['State']['Running'] or old['State']['Paused'] or old['Mounts']
            or host['RestartPolicy']['Name'] == 'always' or host['AutoRemove'] or host['Privileged'] or host.get('CapAdd')
            or host.get('PidMode') or host.get('Devices') or host.get('DeviceRequests')
            or host.get('VolumesFrom') or host.get('Binds') or host.get('Links')
            or host['NetworkMode'] in ('host', 'none') or len(networks) != 1
            or config['User'] != 'app' or config.get('Volumes')
            or '39000/tcp' not in config['ExposedPorts']):
        raise UpdateError('unsupported container configuration')
    network, endpoint = next(iter(networks.items()))
    if endpoint.get('IPAMConfig') or endpoint.get('DriverOpts') or endpoint.get('Links'):
        raise UpdateError('unsupported network configuration')
    bindings = {port: rows for port, rows in old['NetworkSettings']['Ports'].items() if rows}
    if host['PublishAllPorts'] or set(bindings) != set(host['PortBindings'] or {}):
        raise UpdateError('unresolved port binding')
    host = {**host, 'PortBindings': bindings}
    template = image['Config']
    if template['User'] != 'app' or template.get('Volumes'):
        raise UpdateError('unsupported image')
    env = dict(item.split('=', 1) for item in template['Env'])
    for item in config['Env']:
        key, value = item.split('=', 1)
        if key not in ('NODE_VERSION', 'YARN_VERSION', 'PATH'):
            env[key] = value
    labels = dict(config.get('Labels') or {})
    source = 'io.fuba.browser-update.source'
    labels.pop(source, None)
    if source in (template.get('Labels') or {}):
        labels[source] = template['Labels'][source]
    if 'com.docker.compose.image' in labels:
        labels['com.docker.compose.image'] = image['Id']
    aliases = [a for a in endpoint.get('Aliases') or [] if a != old['Id'][:12]]
    settings = {} if network == 'bridge' else {'Aliases': aliases}
    return {
        **config, 'Image': image['Id'], 'Hostname': '', 'Labels': labels,
        'Entrypoint': template['Entrypoint'], 'Cmd': template['Cmd'],
        'Env': [f'{k}={v}' for k, v in env.items()], 'HostConfig': host,
        'NetworkingConfig': {'EndpointsConfig': {network: settings}},
    }


def create(name, config):
    # Send configuration directly to the local engine, never through argv or logs.
    conn = Engine('localhost', timeout=45)
    try:
        conn.request('POST', '/v1.47/containers/create?name=' + name,
                     json.dumps(config).encode(), {'Content-Type': 'application/json'})
        response = conn.getresponse()
        if response.status != 201:
            raise UpdateError(f'create failed (HTTP {response.status})')
        return json.load(response)['Id']
    finally:
        conn.close()


def probe(cid):
    value = docker('exec', cid, 'node', '-e', PROBE)
    if value not in ('idle', 'busy', 'legacy', 'held-idle', 'held-busy'):
        raise UpdateError('invalid health probe')
    return value


def ready(cid, expected):
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        state = inspect(cid)['State']
        if not state['Running']:
            break
        try:
            if (probe(cid) == expected and
                    state.get('Health', {}).get('Status', 'healthy') == 'healthy'):
                return
        except UpdateError:
            pass
        time.sleep(1)
    raise UpdateError('readiness check failed')


def smoke(image):
    cid = docker('run', '-d', '--network', 'none', '--shm-size', '2g', image['Id'])
    try:
        ready(cid, 'idle')
    finally:
        docker('rm', '-f', cid)


def hold_before_start(cid):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w') as archive:
        archive.addfile(tarfile.TarInfo('.fuba-update'))
    docker('cp', '-', cid + ':/home/app/', data=buf.getvalue())


def update(name, old, config, status):
    cid = old['Id']
    backup = name + '.previous-' + secrets.token_hex(5)
    print(f'{name}: rollback name {backup}', flush=True)
    locked = status == 'idle'
    if locked:
        docker('exec', cid, 'mkdir', MARKER)
    new = None
    try:
        if probe(cid) != ('held-idle' if locked else 'legacy'):
            print(f'{name}: deferred (state or activity)')
            return False
        if inspect(name)['Id'] != cid or inspect(cid)['State']['StartedAt'] != old['State']['StartedAt']:
            raise UpdateError('target changed')
        try:
            new = create(name + '.pending-' + secrets.token_hex(5), config)
            hold_before_start(new)
            if probe(cid) != ('held-idle' if locked else 'legacy'):
                docker('rm', new)
                print(f'{name}: deferred (activity during preparation)')
                return False
            docker('stop', '-t', '30', cid)
            docker('rename', cid, backup)
            docker('rename', new, name)
            docker('start', new)
            ready(new, 'held-idle')
            docker('exec', new, 'unlink', MARKER)
        except BaseException:
            if new:
                docker('rm', '-f', new)
            if inspect(cid)['Name'] == '/' + backup:
                docker('rename', cid, name)
            if not inspect(cid)['State']['Running']:
                docker('start', cid)
                ready(cid, 'held-idle' if locked else 'legacy')
            print(f'{name}: rolled back', flush=True)
            raise
        locked = False
        print(f'{name}: updated', flush=True)
        return True
    finally:
        if locked:
            docker('exec', cid, 'rmdir', MARKER)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', required=True, help='reviewed local image tag or ID')
    parser.add_argument('--apply', action='store_true', help='perform the rollout (default: plan only)')
    parser.add_argument('--legacy-drained', action='store_true',
                        help='old clients and VNC access were stopped externally and all old state is disposable')
    parser.add_argument('names', nargs='+')
    args = parser.parse_args()
    if len(set(args.names)) != len(args.names) or not all(
            re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_.-]+', n) for n in args.names):
        parser.error('use unique, exact container names')
    endpoint = os.environ.get('DOCKER_HOST')
    if not endpoint or os.environ.get('DOCKER_CONTEXT'):
        endpoint = subprocess.check_output(
            ['docker', 'context', 'inspect', '--format', '{{.Endpoints.docker.Host}}'],
            text=True, timeout=10).strip()
    if endpoint != 'unix://' + SOCKET:
        parser.error('only the local Docker socket is supported')
    # The abstract socket is released by the kernel even on abrupt termination.
    lock = socket.socket(socket.AF_UNIX)
    if args.apply:
        try:
            lock.bind('\0fuba-browser-safe-update')
        except OSError as error:
            raise UpdateError('cannot acquire the local rollout lock') from error
    image = inspect(args.image, 'image')
    plan = []
    deferred = False
    for name in args.names:
        old = inspect(name)
        if old['Name'] != '/' + name:
            raise UpdateError('exact container names required')
        if old['Image'] == image['Id']:
            if not old['State']['Running'] or probe(old['Id']).startswith('held-'):
                raise UpdateError(f'{name}: current image is stopped or held')
            print(f'{name}: current')
            continue
        config = replacement(old, image)
        status = probe(old['Id'])
        if status == 'idle' or (status == 'legacy' and args.legacy_drained):
            plan.append((name, old, config, status))
            print(f'{name}: candidate ({status}, final check required)')
        else:
            deferred = True
            print(f'{name}: deferred ({status})')
    if args.apply and plan:
        smoke(image)
        for item in plan:
            if not update(*item):
                deferred = True
    return 2 if deferred else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (UpdateError, subprocess.TimeoutExpired, OSError) as error:
        print(error if isinstance(error, UpdateError) else type(error).__name__, file=sys.stderr)
        sys.exit(1)
