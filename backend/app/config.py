from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "qwen3:4b")
    llama_cpp_base_url: str = os.getenv("LLAMA_CPP_BASE_URL", "").strip().rstrip("/")
    model_manager_path: str = os.getenv("INTERACTION_LAB_MODEL_MANAGER", "").strip()
    ollama_timeout_seconds: float = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120"))


settings = Settings()
