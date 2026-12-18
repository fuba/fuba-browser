# Rolling updates for idle Docker browsers

Use this for disposable sessions on a local Linux Docker Engine with API 1.47, the default Unix socket, Python 3.10+ and the Docker CLI. Review the source and pull or build a trusted image first. The tool resolves it to an immutable image ID for the whole run. Only name trusted fuba-browser containers. Docker access grants control of the host.

```sh
python3 -I scripts/safe-update.py --image "$IMAGE" browser1 browser2
python3 -I scripts/safe-update.py --image "$IMAGE" --apply browser1 browser2
```

The first command inspects the targets and probes them inside Docker. A candidate still needs a final check under the maintenance lock. The second command smoke-tests the image without external networking and updates candidates in order. Use one name first for a canary. Exit 0 means all requested operations succeeded, 2 means some targets were deferred and 1 means a failure stopped the run. Earlier successful updates stay in place.

The launcher command `fuba-browser update -n browser1` pulls the selected image and runs the guarded update for one browser. For a standalone installation set `FBB_UPDATE_TOOL` to the absolute path of a reviewed copy of `scripts/safe-update.py`. A missing helper leaves the running container untouched. The existing container supplies the port bindings and environment. Use a separate maintenance window for configuration changes.

## When a browser can be replaced

Drain external workers first. Idle checks cannot detect a future operation between steps of a client job. Keep other deployment tools paused. The API rejects new work with HTTP 503 during the final checks. GET and HEAD probes to `/health` continue to work. A successful update briefly interrupts connections.

The updater defers recent or unfinished requests, live VNC credentials and connected VNC clients. A browser must have one blank page, no tracked downloads, no service workers and no cookies or origin data reported by Playwright. Wait at least 60 seconds after the last client response. A disconnected request without a finished response can keep the guard busy. The updater never resets a session to make it eligible. It does not migrate browser memory, tokens, files or runtime settings.

Older versions without the guard are deferred by default. For the initial transition only, isolate all clients including VNC, finish any jobs and confirm the session is disposable before adding `--legacy-drained`. The old API can check the current URL, cookie count and download history but cannot lock out new work or prove that other tabs and storage are empty. The destination must support the guard.

Use single-network, unprivileged app containers without mounts, extra capabilities, devices, static IPs or an always-restart policy. Keep Compose definitions synchronized separately. Stopped backups retain their Compose labels. Review and remove those backups after verification before running Compose reconciliation.

## Recovery

A replacement starts with a maintenance marker. It must pass the API probe, VNC listener checks and any Docker health check before accepting work. If startup or verification fails the updater removes the candidate, restores the old name and starts the old container. A successful run leaves the stopped original under the printed rollback name.

A host crash, forced termination or Docker daemon failure may require manual recovery. Stop automation and inspect `docker ps -a --no-trunc`, image IDs and the printed rollback name. Identify the original, any pending candidate and the current owner of the name. Keep only one running. If necessary stop and rename the candidate, rename the original back and start it. Verify health before reopening traffic. Once no updater is running, clear a stale marker on the chosen healthy container with `docker exec NAME rmdir /home/app/.fuba-update` for an original or `docker exec NAME unlink /home/app/.fuba-update` for a candidate. Confirm that the API accepts requests before resuming workers.

Run `python3 -I scripts/test-safe-update.py "$IMAGE"` to exercise a temporary browser and Docker network, including injected verification failure and rollback. If the default network pools are full, append `--subnet` and a free test CIDR.
