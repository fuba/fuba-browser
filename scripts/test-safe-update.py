# SPDX-License-Identifier: MIT
"""Exercise a real local Docker engine with a trusted, gate-capable image."""
import importlib.util
from pathlib import Path
import secrets
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('updater', Path(__file__).with_name('safe-update.py'))
u = importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)


def test_rollout(image):
    name = 'fuba-test-' + secrets.token_hex(8)
    label = 'test.fuba.update=' + name
    docker = u.docker
    docker('network', 'create', *sys.argv[2:], name)
    try:
        cid = docker('run', '-d', '--label', label, '--label', 'io.fuba.browser-update.source=previous', '--network', name, '--network-alias', 'browser',
                     '--name', name, '-p', '127.0.0.1::39000', '--shm-size', '2g', image['Id'])
        u.ready(cid, 'idle')
        original = u.inspect(cid)
        config = u.replacement(original, image)
        ready = u.ready

        def fail_candidate(target, expected):
            ready(target, expected)
            if target != cid:
                raise u.UpdateError('injected failure')

        with patch.object(u, 'ready', fail_candidate):
            try:
                u.update(name, original, config, 'idle')
                raise AssertionError('failed check did not trigger rollback')
            except u.UpdateError as error:
                assert str(error) == 'injected failure', error
        assert u.inspect(name)['Id'] == cid
        assert u.probe(cid) == 'idle'
        assert u.update(name, u.inspect(cid), config, 'idle')
        current = u.inspect(name)
        assert current['Id'] != cid
        source = 'io.fuba.browser-update.source'
        assert current['Config']['Labels'].get(source) == (image['Config'].get('Labels') or {}).get(source)
        assert current['NetworkSettings']['Ports'] == original['NetworkSettings']['Ports']
        assert 'browser' in current['NetworkSettings']['Networks'][name]['Aliases']
        assert u.probe(current['Id']) == 'idle'
        docker('exec', current['Id'], 'node', '-e',
               "fetch('http://127.0.0.1:39000/api/session').then(r=>{if(!r.ok)process.exit(1)})")
        assert u.probe(current['Id']) == 'busy'
        assert not u.update(name, current, config, 'idle')
        assert u.inspect(name)['Id'] == current['Id']
        assert u.probe(current['Id']) == 'busy'
        print('rollback, cutover, port, alias and busy checks passed')
    finally:
        for item in docker('ps', '-aq', '--filter', 'label=' + label).split():
            docker('rm', '-f', item)
        docker('network', 'rm', name)


if __name__ == '__main__':
    test_rollout(u.inspect(sys.argv[1], 'image'))
