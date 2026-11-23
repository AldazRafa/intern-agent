# Setup

Python 3.11 or newer. Model names come from `.env`, and nothing in the repo assumes CUDA. Windows with an NVIDIA driver and macOS Apple Silicon both run the same tags: Ollama uses the GPU on Windows when the driver is present, and Metal on Apple Silicon.

Install [Ollama](https://ollama.com/download), then pull the chat model, the baseline embeddings, the comparison embeddings, and the output judge:

```bash
ollama pull qwen3:8b
ollama pull nomic-embed-text
ollama pull embeddinggemma
ollama pull granite3-guardian:2b
```

`qwen3:8b` is the working chat default. `nomic-embed-text` is the baseline embedding model. `embeddinggemma` is only the comparison run (`EMBEDDING_COMPARE`). `granite3-guardian:2b` is the output judge, not the chat model.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --app-dir backend
pytest
```

**macOS (Apple Silicon)**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --app-dir backend
pytest
```

`http://127.0.0.1:8000/health` returns `{"ok": true, "model": "qwen3:8b", "demo_mode": false}` when that is the model in `.env` and `DEMO_MODE` is false. The probe does not call Ollama.

## Run the API

From the repo root, with the virtual environment active:

```bash
uvicorn app.main:app --reload --app-dir backend
```

Open `http://localhost:8000/docs`. That page lists `/health`, `/passport`, and `/ask`. The imports are `app.`, so `--app-dir backend` is required.

`pytest` runs the mocked client tests without a model. Tests marked `ollama` call the local server and are skipped when `ollama serve` is down. Skip them on purpose with `pytest -m "not ollama"`.
