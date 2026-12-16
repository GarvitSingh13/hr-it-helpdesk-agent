"""Container startup entrypoint: seed Postgres, ingest RAG policies, launch Streamlit."""

from __future__ import annotations

import os
import sys

from db.seed import seed_database
from rag.ingest import ingest_policies


def main() -> None:
    print("[docker_start] Seeding PostgreSQL database...", flush=True)
    db_counts = seed_database()
    print(f"[docker_start] Database ready: {db_counts}", flush=True)

    print("[docker_start] Ingesting HR/IT policies into ChromaDB...", flush=True)
    rag_stats = ingest_policies()
    print(f"[docker_start] RAG collection ready: {rag_stats}", flush=True)

    print("[docker_start] Launching Streamlit on 0.0.0.0:8501...", flush=True)
    os.execvp(
        sys.executable,
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            "app/streamlit_app.py",
            "--server.port=8501",
            "--server.address=0.0.0.0",
            "--server.headless=true",
        ],
    )


if __name__ == "__main__":
    main()
