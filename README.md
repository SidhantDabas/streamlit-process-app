# Process CSV Processing App

A production-style Streamlit app scaffold that ingests CSV files, validates/normalizes process-step records, and generates summary reports.

This project is a Streamlit-based CSV processing tool for process-step data. It ingests uploaded CSV files, normalizes fields (such as timestamps, IDs, and durations), validates schema and values, highlights issues, and lets users download cleaned outputs and validation reports.

## Demo

![Process CSV App Demo](demo.gif)

## Live App

- Azure Container App: `https://process-app-demo.icydesert-b3c4c22a.australiaeast.azurecontainerapps.io/`

## Project structure

- `app/main.py` - Streamlit entrypoint
- `src/process_app/` - core I/O, validation, transform, report, and models modules
- `tests/` - test suite
- `sample_data/` - example CSV inputs

## Run locally

```bash
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS/Linux
# source .venv/bin/activate

pip install --upgrade pip
pip install -r requirements.runtime.txt
streamlit run app/main.py
# If the `streamlit` command is not on PATH:
# python -m streamlit run app/main.py
```

## Run with Docker

```bash
docker build -t process-app .
docker run -p 8501:8501 process-app
```

## Dependency files

- `requirements.runtime.txt` - runtime dependencies required to run the Streamlit app
- `requirements.txt` - full development dependencies (runtime + test/lint/type-check tools)

## Notes

- The app uses `src/` imports and the Docker image sets `PYTHONPATH=/app/src`.
- `pyproject.toml` configures `ruff`, `black`, `mypy`, and `pytest` with sensible defaults.


