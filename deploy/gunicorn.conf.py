"""gunicorn settings that every start command shares (systemd unit, Dockerfile, Procfile, render.yaml).

    gunicorn -c deploy/gunicorn.conf.py -w 1 --threads 8 -t 300 --keep-alive 75 --graceful-timeout 30 -b 127.0.0.1:8081 server.app:app

``when_ready`` runs once, in the master process, when it starts listening: it is where the background preparation of the cited
pages and sheets begins (``DRISHTI_PREPARE=0`` turns that off). Importing ``server.app`` (tests, scripts, ``kill -HUP`` reloads) never
starts it. The preparation process is a child of the service, so ``systemctl stop`` ends it with the service (KillMode=control-group).
"""


def when_ready(server):
    """Start the background preparation (a no-op without a dataset folder or with ``DRISHTI_PREPARE=0``)."""
    from server import prepare

    proc = prepare.start_at_boot()
    server.log.info("background preparation %s", f"started (pid {proc.pid})" if proc else "not started")
