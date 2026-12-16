FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# libgomp1 is required on Debian slim by ctranslate2 / faster-whisper / onnxruntime
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# Install CPU-only PyTorch first so sentence-transformers does not pull CUDA wheels
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY agent ./agent
COPY guardrails ./guardrails
COPY mcp_server ./mcp_server
COPY rag ./rag
COPY voice ./voice
COPY db ./db
COPY data/policies ./data/policies
COPY scripts ./scripts

EXPOSE 8501

CMD ["python", "-m", "scripts.docker_start"]
