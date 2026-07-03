# ⚡ The Small-Model Prompting Pipeline ⚡

A terminal-based CLI prompting pipeline designed to generate and refine premium, HTML-based browser games using open-source models (specifically `qwen/qwen3-coder:free` via the OpenRouter API). It demonstrates how a structured sequence of specialized agent prompts can produce high-fidelity results comparable to frontier models (like Claude 3.5 Sonnet).

---

## 🎮 Features

The pipeline supports two generation paths:
1. **Path A: The Baseline (Simple Prompt)**: A single direct prompt to the coder model.
2. **Path B: The Structured Sequence**: A multi-agent workflow where specialized agent personas collaborate:
   - **UX Designer**: Defines the visual design, typography, and game feel (< 30 lines).
   - **Architect**: Designs the code structure, state management, and Web Audio API/particle blueprints.
   - **Coder**: Implements the complete, self-contained single-file HTML/CSS/JS game.
   - **Verifier**: Audits the code for bugs, mobile responsiveness, and polish, running an iterative **Fix Loop** (up to 3 times) to apply refinements.

---

## 🚀 Quick Start Guide

Follow these steps to set up and run the pipeline on your machine.

### 1. Prerequisites
Ensure you have **Python 3.10+** installed on your system.

### 2. Set Up Virtual Environment (Recommended)
It is recommended to run the project in a virtual environment to keep dependencies isolated:

```bash
# Create a virtual environment
python -m venv .venv

# Activate the virtual environment:
# On Windows (PowerShell):
.venv\Scripts\Activate.ps1

# On Windows (Command Prompt):
.venv\Scripts\activate.bat

# On macOS/Linux:
source .venv/bin/activate
```

### 3. Install Dependencies
Install the required packages using pip:
```bash
pip install -r requirements.txt
```

### 4. Set Up OpenRouter API Key
The pipeline uses the OpenRouter API. You will need an API Key from your [OpenRouter Keys page](https://openrouter.ai/keys).

* **Option A (Automatic)**: Just run the program! If the key is missing, the CLI will prompt you to enter it and will automatically save it to a `.env` file in the project root.
* **Option B (Manual)**: Create a file named `.env` in the root directory and add your key:
  ```env
  OPENROUTER_API_KEY=your_openrouter_api_key_here
  ```

---

## 💻 How to Run

### Run the Pipeline / Local API Server
This project now exposes a local HTTP API that runs the structured-only pipeline (UX → Architect → Coder → Verifier) and returns the final single-file HTML game. The simple/baseline prompt path has been removed — the API implements the structured PRD.

Run the FastAPI server with Uvicorn:
```bash
# from project root
uvicorn server:app --host 0.0.0.0 --port 8000 --reload
```

API endpoint:

POST /generate
Content-Type: application/json

Request body:
```json
{ "game": "dino", "stream": false }
```

Successful response (200):
```json
{
   "game": "dino",
   "method": "structured",
   "html": "<html>...</html>",
   "output_path": "outputs/dino_structured_qwen.html",
   "log_path": "logs/dino_structured_qwen_log_YYYYMMDD_HHMMSS.json",
   "phases": { "ux": "...", "architect": "...", "coder": "...", "verifier": "..." }
}
```

Example curl call:
```bash
curl -X POST http://localhost:8000/generate \
   -H "Content-Type: application/json" \
   -d '{"game": "dino", "stream": false}'
```

Notes:
- The server writes the generated game HTML to `outputs/` and logs to `logs/` automatically.
- Ensure `OPENROUTER_API_KEY` is set in `.env` or the environment before calling the API.

### 2. Run the Unit Tests
To verify the pipeline logic and mock API calls, run:
```bash
python -m unittest test_pipeline.py
```

---

## 🕹️ How to Play the Generated Games

All games are generated as **100% self-contained, single-file HTML documents** in the `outputs/` folder.

1. Locate the generated game in the `outputs/` directory:
   * e.g., `outputs/tic_tac_toe_structured_qwen.html`
2. **Double-click** the `.html` file to open and play it directly in any modern web browser (Chrome, Firefox, Safari, Edge).
3. Alternatively, you can spin up a local web server in the project directory to serve the games:
   ```bash
   python -m http.server 8000
   ```
   Then open your browser and navigate to: `http://localhost:8000/outputs/`

---

## 📁 Project Directory Structure

```text
├── outputs/            # Final generated single-file HTML games
├── logs/               # Full JSON logs and Markdown summaries of runs
├── agents.py           # System prompts & user templates for all agents
├── pipeline.py         # Main execution logic for Path A and Path B
├── main.py             # CLI entry point and user interface
├── config.py           # API configuration and model settings
├── test_pipeline.py    # Unit tests for the prompting pipeline
├── requirements.txt    # Python dependencies
└── .env                # (Auto-generated) Stores your Hugging Face Token
```
