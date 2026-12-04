# EDWARD AI — JARVIS-Style Personal Voice Assistant

EDWARD AI is a modular, real-time personal AI assistant for Windows featuring natural voice interaction, wake-word activation (`"Hey Edward"`), configurable LLM reasoning (Anthropic Claude, OpenAI, Ollama, or offline local fallback), allowlisted Windows automation, and a futuristic PySide6 JARVIS dashboard.

## Setup & Installation

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` to add your `ANTHROPIC_API_KEY` (or `OPENAI_API_KEY`) and customize `EDWARD_APPROVED_FOLDERS`.

## Running EDWARD AI

- **Full Desktop Dashboard + Voice + Backend:**
  ```powershell
  .\.venv\Scripts\python.exe main.py
  ```
- **Headless Backend Only:**
  ```powershell
  .\.venv\Scripts\python.exe main.py --headless
  ```

## Running Tests

```powershell
.\.venv\Scripts\pytest.exe -v
```
