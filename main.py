"""Buildkite agents running inside Render Workflow tasks.

Four tasks are registered, named buildkite_agent_1 .. buildkite_agent_4.
Every task runs the exact same buildkite-agent command on the 8c-32g
plan (8 CPU / 32 GB); only the agent name/tag carry the task number so
the agents are distinguishable in Buildkite.

One workflow run = one agent. The agent takes jobs back-to-back with no
disconnect-after-job and no disconnect-after-idle-timeout. It only stops
when Render hits the 24-hour task timeout, when the run is cancelled in
Render, or when the agent process itself exits with an error.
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


def agent_command(task_number: int) -> list[str]:
    tags = (
        f"queue={agent_queue()},os=linux,render-workflow=true,"
        f"task=buildkite_agent_{task_number}"
    )
    extra_tags = os.environ.get("BUILDKITE_AGENT_EXTRA_TAGS", "").strip()
    if extra_tags:
        tags = f"{tags},{extra_tags}"

    base_name = os.environ.get("BUILDKITE_AGENT_NAME", "").strip() or "render"
    name = f"{base_name}-{task_number}-{socket.gethostname()}"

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


def run_agent(task_number: int) -> int:
    for path in (
        "/tmp/buildkite-builds",
        "/tmp/buildkite-hooks",
        "/tmp/buildkite-plugins",
    ):
        os.makedirs(path, exist_ok=True)

    command = agent_command(task_number)
    print(f"Task: buildkite_agent_{task_number}", flush=True)
    print(f"Queue: {agent_queue()}", flush=True)
    print(f"Menjalankan: {' '.join(command)}", flush=True)
    print(
        "Tanpa disconnect-after-job / idle-timeout: agent ambil job terus "
        "sampai timeout Render 24 jam atau run di-cancel manual.",
        flush=True,
    )
    return subprocess.run(command, env=agent_env()).returncode


def _run_task(task_number: int) -> int:
    exit_code = run_agent(task_number)
    if exit_code != 0:
        raise RuntimeError(f"buildkite-agent keluar dengan kode {exit_code}")
    return exit_code


# Empat task, nama urut, command dan setting persis sama:
# plan 8c-32g (8 CPU / 32 GB, $2.50/jam prorata per detik),
# timeout 86400 detik (24 jam, maksimum Render Workflows), tanpa retry.
@app.task(
    name="buildkite_agent_1",
    plan="8c-32g",
    timeout_seconds=86400,
    retry=Retry(max_retries=0, wait_duration_ms=1000),
)
def buildkite_agent_1(ctx: TaskContext) -> int:
    return _run_task(1)


@app.task(
    name="buildkite_agent_2",
    plan="8c-32g",
    timeout_seconds=86400,
    retry=Retry(max_retries=0, wait_duration_ms=1000),
)
def buildkite_agent_2(ctx: TaskContext) -> int:
    return _run_task(2)


@app.task(
    name="buildkite_agent_3",
    plan="8c-32g",
    timeout_seconds=86400,
    retry=Retry(max_retries=0, wait_duration_ms=1000),
)
def buildkite_agent_3(ctx: TaskContext) -> int:
    return _run_task(3)


@app.task(
    name="buildkite_agent_4",
    plan="8c-32g",
    timeout_seconds=86400,
    retry=Retry(max_retries=0, wait_duration_ms=1000),
)
def buildkite_agent_4(ctx: TaskContext) -> int:
    return _run_task(4)


if __name__ == "__main__":
    app.start()
