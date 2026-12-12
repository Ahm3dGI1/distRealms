import subprocess
import sys
import threading
import time
from pathlib import Path

from ..game.match import Match
from .server import LocalHost


def launch_test(world, rules):
    host = LocalHost(Match(world, rules))
    thread = threading.Thread(target=host.serve, daemon=True)
    thread.start()
    processes = []
    root = Path(__file__).resolve().parents[3]
    try:
        for _ in range(2):
            processes.append(
                subprocess.Popen(
                    [sys.executable, str(root / 'main.py'), '--join', '--port', str(host.port)],
                    cwd=root,
                )
            )
        while True:
            exit_codes = [process.poll() for process in processes]
            if any(code not in (None, 0) for code in exit_codes):
                raise RuntimeError('A player window could not start.')
            if (
                all(code is not None for code in exit_codes)
                or not thread.is_alive()
                or (not host.started and any(code is not None for code in exit_codes))
            ):
                break
            time.sleep(0.1)
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        host.stop_event.set()
        thread.join(timeout=3)
