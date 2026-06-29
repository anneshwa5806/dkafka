# ⚡ The Small-Model Prompting Pipeline ⚡

A terminal-based CLI prompting pipeline designed to generate and refine premium, HTML-based browser games using open-source models (specifically `Qwen3-Coder-30B` via the Hugging Face Serverless Inference API). It demonstrates how a structured sequence of specialized agent prompts can produce high-fidelity results comparable to frontier models (like Claude 3.5 Sonnet).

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

### 4. Set Up Hugging Face Token
The pipeline uses the Hugging Face Serverless Inference API. You will need a User Access Token from your [Hugging Face Settings](https://huggingface.co/settings/tokens).

* **Option A (Automatic)**: Just run the program! If the token is missing, the CLI will prompt you to enter it and will automatically save it to a `.env` file in the project root.
* **Option B (Manual)**: Create a file named `.env` in the root directory and add your token:
  ```env
  HF_TOKEN=your_huggingface_token_here
  ```

---

## 💻 How to Run

### 1. Run the Game Generator Pipeline
Start the interactive CLI by running:
```bash
python main.py
```
**Interactive Prompt Steps**:
1. **Enter the name of the game**: e.g., `snake`, `tetris`, `tic tac toe`, `pacman`.
2. **Select Prompting Method**:
   * Choose `1` for the Simple Prompt (Baseline Path A).
   * Choose `2` for the Structured Prompt (Multi-Agent Path B).

The pipeline will run and output the generated files to the `outputs/` directory and log files to the `logs/` directory.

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
