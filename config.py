import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
env_path = Path(".") / ".env"
load_dotenv(dotenv_path=env_path)

# Hugging Face Configuration
HF_TOKEN = os.getenv("HF_TOKEN", "")
API_URL = "https://router.huggingface.co/v1"

# Default Models (Hugging Face Serverless Inference API)
DEFAULT_CODER_MODEL = "Qwen/Qwen3-Coder-30B-A3B-Instruct:featherless-ai"
DEFAULT_UX_ARCHITECT_MODEL = "Qwen/Qwen3-Coder-30B-A3B-Instruct:featherless-ai"
DEFAULT_MAX_TOKENS = 8192

# Directory settings
OUTPUT_DIR = Path(".") / "outputs"
LOGS_DIR = Path(".") / "logs"

# Ensure directories exist
OUTPUT_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

def is_api_key_set() -> bool:
    """Check if the Hugging Face Token is configured."""
    return bool(HF_TOKEN.strip())

def save_api_key(api_key: str) -> None:
    """Save the Hugging Face Token to the .env file."""
    global HF_TOKEN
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
        if line.strip().startswith("HF_TOKEN="):
            new_lines.append(f"HF_TOKEN={api_key}\n")
            key_found = True
        elif line.strip().startswith("OPENROUTER_API_KEY="):
            # Remove OpenRouter key to avoid confusion
            continue
        else:
            new_lines.append(line)
            
    if not key_found:
        new_lines.append(f"HF_TOKEN={api_key}\n")
        
    # Write back to .env
    with open(env_path, "w", encoding="utf-8") as f:
        f.writelines(new_lines)
        
    # Update current session value
    HF_TOKEN = api_key
    # Reload env
    load_dotenv(dotenv_path=env_path)
