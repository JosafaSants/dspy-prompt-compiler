# dspy-prompt-compiler

A DSPy-based prompt compiler/optimizer that uses LLMs (OpenAI, Anthropic, Gemini) to automatically compile and optimize prompts. The backend is a FastAPI service. The NYT API is used as a data source for training/evaluation examples.

## Roadmap

| Version | Status | Description |
|---------|--------|-------------|
| v0.1 | ✅ Complete | Data collector — fetches & filters Business/Economy articles from NYT Archive API |
| v0.2 | 🔲 Planned | DSPy compiler — define signatures and optimize prompts against the dataset |
| v0.3 | 🔲 Planned | FastAPI layer — expose endpoints for prompt compilation |

## Setup

```bash
python -m venv .venv
source .venv/Scripts/activate   # Windows (bash)
pip install -r requirements.txt
cp .env.example .env             # fill in API keys
```

> **Windows / SSL note:** if you get SSL certificate errors, install `pip-system-certs`:
> ```bash
> pip install pip-system-certs
> ```

Required environment variables (see `.env.example`):
- `NYT_API_KEY`, `NYT_SECRET_KEY`
- `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`
- `API_HOST` (default: `http://localhost:8000`)

## Usage

### Collector

Fetches and filters Business/Economy articles from the [NYT Archive API](https://developer.nytimes.com/docs/archive-product/1/overview).

```bash
# Collect the last 3 months (auto-detects current date)
python -m backend.src.collector --months-back 3

# Collect a specific year and one or more months
python -m backend.src.collector --year 2024 --month 1 --month 2 --month 3

# Collect an entire year
python -m backend.src.collector --year 2023

# Merge new results into an existing file (deduplicates by _id)
python -m backend.src.collector --months-back 1 --merge

# Write to a custom output path
python -m backend.src.collector --months-back 3 --output data/raw/my_dataset.json
```

**CLI options:**

| Flag | Description |
|------|-------------|
| `--year INT` | Year to collect (required unless `--months-back` is set) |
| `--month INT` | Month number (repeatable). Defaults to all 12 months when only `--year` is given |
| `--months-back N` | Collect the last N months from today (overrides `--year`/`--month`) |
| `--output PATH` | Output JSON file (default: `data/raw/articles.json`) |
| `--merge` | Merge with existing output file, deduplicating by `_id` |

The collector waits 12 seconds between requests to respect the NYT rate limit and prints a final report with total count and per-section distribution. A warning is shown if fewer than 30 articles are collected.

**Results:** 1 078 articles collected across Feb–Apr 2026 (`data/raw/articles.json`).

## Architecture

```
backend/
  src/
    collector.py   # Data collection (NYT API → training examples)
```

Intended pipeline:
1. **Collector** (`collector.py`) — fetches data from the NYT API to build training/evaluation datasets ✅
2. **Compiler** — uses DSPy to optimize prompts against the dataset *(planned)*
3. **API** — FastAPI layer exposing endpoints for prompt compilation *(planned)*

DSPy is the core framework: define a `dspy.Signature` and `dspy.Module`, then use a DSPy optimizer (e.g., `BootstrapFewShot`, `MIPROv2`) to compile the module against labeled examples.

## Testing

```bash
pytest
pytest --cov=backend/src --cov-report=term-missing   # with coverage
pytest -m unit        # unit tests only
pytest -m integration # integration tests only
```
