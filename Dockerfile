# Ambil binary buildkite-agent resmi, lalu jalankan dari image Python
# karena Render Workflow task didefinisikan pakai Render SDK for Python.
FROM buildkite/agent:4-ubuntu AS agent

FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    BUILDKITE_AGENT_BIN=/usr/local/bin/buildkite-agent

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        wget \
        curl \
        sudo \
        bash \
        ca-certificates \
        curl \
        dbus \
        git \
        git-lfs \
        openssh-client \
        procps \
    && rm -rf /var/lib/apt/lists/*

COPY --from=agent /usr/local/bin/buildkite-agent /usr/local/bin/buildkite-agent
RUN test -x /usr/local/bin/buildkite-agent

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY main.py .

CMD ["python", "main.py"]
