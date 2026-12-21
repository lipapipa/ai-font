"""Interruptible worker execution. Each background action owns its own job."""
import subprocess
import sys
import threading
import time
from contextvars import ContextVar

current_job = ContextVar('current_job', default=None)


class Cancelled(RuntimeError):
    pass


class Job:
    def __init__(self):
        self.stop = threading.Event()
        self.running = threading.Event()

    def cancel(self):
        self.stop.set()

    def check(self):
        if self.stop.is_set():
            raise Cancelled('Генерация отменена')

    def call(self, fn, *args, **kwargs):
        token = current_job.set(self)
        try:
            self.check()
            return fn(*args, **kwargs)
        finally:
            current_job.reset(token)


def run_worker(command, *, timeout, cwd):
    job = current_job.get()
    options = dict(cwd=cwd, encoding='utf-8', errors='replace',
                   creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
    if job is None:
        return subprocess.run(command, timeout=timeout, capture_output=True, **options)
    job.check()
    end = time.monotonic() + timeout
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **options) as proc:
        job.running.set()
        try:
            while True:
                job.check()
                remaining = end - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, timeout)
                try:
                    out, err = proc.communicate(timeout=min(.12, remaining))
                    job.check()
                    return subprocess.CompletedProcess(command, proc.returncode, out, err)
                except subprocess.TimeoutExpired:
                    continue
        finally:
            job.running.clear()
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
