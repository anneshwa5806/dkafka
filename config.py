import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
env_path = Path(".") / ".env"
load_dotenv(dotenv_path=env_path)

# OpenRouter Configuration
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
API_URL = os.getenv("API_URL", "https://openrouter.ai/api/v1")

# Default Models (OpenRouter API)
# Use a supported Qwen model for the structured pipeline phases.
MODEL_QWEN_3_7 = os.getenv("MODEL_QWEN_3_7", "qwen/qwen3-coder:free")
DEFAULT_CODER_MODEL = MODEL_QWEN_3_7
DEFAULT_UX_ARCHITECT_MODEL = MODEL_QWEN_3_7
DEFAULT_MAX_TOKENS = int(os.getenv("DEFAULT_MAX_TOKENS", "8192"))

# Local server settings
SERVER_HOST = os.getenv("SERVER_HOST", "0.0.0.0")
SERVER_PORT = int(os.getenv("SERVER_PORT", "8000"))

# Directory settings
OUTPUT_DIR = Path(".") / "outputs"
LOGS_DIR = Path(".") / "logs"

# Ensure directories exist
OUTPUT_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

def is_api_key_set() -> bool:
    """Check if the OpenRouter API Key is configured."""
    return bool(OPENROUTER_API_KEY.strip())

def save_api_key(api_key: str) -> None:
    """Save the OpenRouter API Key to the .env file."""
    global OPENROUTER_API_KEY
    api_key = api_key.strip()
    
    # Read existing env file if it exists
    lines = []
    if env_path.exists():
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
            
    # Update or add the key
    key_found = False
    new_lines = []
    for line in lines:
        if line.strip().startswith("OPENROUTER_API_KEY="):
            new_lines.append(f"OPENROUTER_API_KEY={api_key}\n")
            key_found = True
        elif line.strip().startswith("HF_TOKEN="):
            # Remove HF_TOKEN to avoid confusion
            continue
        else:
            new_lines.append(line)
            
    if not key_found:
        new_lines.append(f"OPENROUTER_API_KEY={api_key}\n")
        
    # Write back to .env
    with open(env_path, "w", encoding="utf-8") as f:
        f.writelines(new_lines)
        
    # Update current session value
    OPENROUTER_API_KEY = api_key
    # Reload env
    load_dotenv(dotenv_path=env_path)
