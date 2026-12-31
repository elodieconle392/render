"""Buildkite agent running inside a Render Workflow task.

One workflow run = one agent on the 8c-32g plan (8 CPU / 32 GB).
The agent takes jobs back-to-back with no disconnect-after-job and no
disconnect-after-idle-timeout. It only stops when Render hits the
24-hour task timeout, when the run is cancelled in Render, or when
the agent process itself exits with an error.
"""

import os
import socket
import subprocess

from render import Retry, TaskContext, Workflows

app = Workflows()

# Env vars that would make the agent disconnect on its own. They are
# stripped from the agent's environment so the only bound on the run
# is Render's task timeout.
BLOCKED_AGENT_ENV = (
    "BUILDKITE_AGENT_DISCONNECT_AFTER_JOB",
    "BUILDKITE_AGENT_DISCONNECT_AFTER_IDLE_TIMEOUT",
    "BUILDKITE_AGENT_DISCONNECT_AFTER_UPTIME",
)


def agent_queue() -> str:
    queue = os.environ.get("BUILDKITE_QUEUE", "render").strip()
    if not queue or any(c in queue for c in " ,\t"):
        raise RuntimeError(f"BUILDKITE_QUEUE tidak valid: {queue!r}")
    return queue


def agent_command() -> list[str]:
    tags = f"queue={agent_queue()},os=linux,render-workflow=true"
    extra_tags = os.environ.get("BUILDKITE_AGENT_EXTRA_TAGS", "").strip()
    if extra_tags:
        tags = f"{tags},{extra_tags}"

    name = os.environ.get("BUILDKITE_AGENT_NAME", "").strip()
    if not name:
        name = f"render-{socket.gethostname()}"

    binary = os.environ.get("BUILDKITE_AGENT_BIN", "buildkite-agent")
    return [
        binary,
        "start",
        "--name",
        name,
        "--tags",
        tags,
        "--build-path",
        "/tmp/buildkite-builds",
        "--hooks-path",
        "/tmp/buildkite-hooks",
        "--plugins-path",
        "/tmp/buildkite-plugins",
    ]


def agent_env() -> dict[str, str]:
    env = dict(os.environ)
    for key in BLOCKED_AGENT_ENV:
        env.pop(key, None)
    if not env.get("BUILDKITE_AGENT_TOKEN"):
        raise RuntimeError(
            "BUILDKITE_AGENT_TOKEN belum diset. "
            "Tambahkan sebagai environment variable di Render Workflow service."
        )
    return env


def run_agent() -> int:
    for path in (
        "/tmp/buildkite-builds",
        "/tmp/buildkite-hooks",
        "/tmp/buildkite-plugins",
    ):
        os.makedirs(path, exist_ok=True)

    command = agent_command()
    print(f"Queue: {agent_queue()}", flush=True)
    print(f"Menjalankan: {' '.join(command)}", flush=True)
    print(
        "Tanpa disconnect-after-job / idle-timeout: agent ambil job terus "
        "sampai timeout Render 24 jam atau run di-cancel manual.",
        flush=True,
    )
    return subprocess.run(command, env=agent_env()).returncode


@app.task(
    name="buildkite_agent",
    plan="8c-32g",  # 8 CPU / 32 GB, $2.50/jam prorata per detik
    timeout_seconds=86400,  # 24 jam, maksimum Render Workflows
    retry=Retry(max_retries=0, wait_duration_ms=1000),
)
def buildkite_agent(ctx: TaskContext) -> int:
    exit_code = run_agent()
    if exit_code != 0:
        raise RuntimeError(f"buildkite-agent keluar dengan kode {exit_code}")
    return exit_code


if __name__ == "__main__":
    app.start()
