# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A DSPy-based prompt compiler/optimizer that uses LLMs (OpenAI, Anthropic, Gemini) to automatically compile and optimize prompts. The backend is a FastAPI service. The NYT API is used as a data source for training/evaluation examples.

## Setup

```bash
python -m venv .venv
source .venv/Scripts/activate   # Windows (bash)
pip install -r requirements.txt
cp .env.example .env             # fill in API keys
```

Required environment variables (see `.env.example`):
- `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`
- `NYT_API_KEY`, `NYT_SECRET_KEY`
- `API_HOST` (default: `http://localhost:8000`)

## Running the Backend

```bash
uvicorn backend.src.main:app --reload
```

## Testing

```bash
pytest
pytest --cov=backend/src --cov-report=term-missing   # with coverage
pytest -m unit        # unit tests only
pytest -m integration # integration tests only
```

## Code Style

- Format with **black**, sort imports with **isort**, lint with **ruff**
- Type annotations required on all function signatures
- Prefer frozen `@dataclass` or `NamedTuple` for immutable data structures
- Use `logging` module instead of `print()`
- Secrets via `os.environ["KEY"]` (raises on missing), loaded with `python-dotenv`

## Architecture

```
backend/
  src/
    collector.py   # Data collection (NYT API → training examples)
```

The intended pipeline:
1. **Collector** (`collector.py`) — fetches data from the NYT API to build training/evaluation datasets
2. **Compiler** — uses DSPy to optimize prompts against the dataset (not yet implemented)
3. **API** — FastAPI layer exposing endpoints for prompt compilation (not yet implemented)

DSPy is the core framework: define a `dspy.Signature` and `dspy.Module`, then use a DSPy optimizer (e.g., `BootstrapFewShot`, `MIPROv2`) to compile the module against labeled examples.
