from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "memory.db"
MEMORY_MD_PATH = DATA_DIR / "memory.md"
PERSONA_PATH = PROJECT_ROOT / "persona.md"

OLLAMA_URL = "http://localhost:11434"
CODER_MODEL = "qwen2.5-coder:7b"
VISION_MODEL = "qwen2.5vl:7b"
PROXY_HOST = "127.0.0.1"
PROXY_PORT = 8100
