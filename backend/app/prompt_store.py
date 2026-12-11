from dataclasses import dataclass
from pathlib import Path


PROMPT_DIRECTORY = Path(__file__).resolve().parent / "prompts"
PROMPT_METADATA = {
    "v1": {"label": "V1 · Genérica", "title": "Instruções genéricas"},
    "v2": {"label": "V2 · Explícita", "title": "Regras explícitas"},
    "v3": {"label": "V3 · Few-shot", "title": "Regras com exemplos"},
}


class UnknownPromptVersion(ValueError):
    pass


@dataclass(frozen=True)
class PromptVersion:
    version: str
    label: str
    title: str
    content: str


def load_prompt_version(version: str) -> PromptVersion:
    metadata = PROMPT_METADATA.get(version)
    if metadata is None:
        raise UnknownPromptVersion(version)

    prompt_path = PROMPT_DIRECTORY / f"{version}.md"
    content = prompt_path.read_text(encoding="utf-8")
    if not content.strip():
        raise RuntimeError(f"O arquivo de prompt {version} está vazio.")

    return PromptVersion(
        version=version,
        label=metadata["label"],
        title=metadata["title"],
        content=content,
    )


def list_prompt_versions() -> list[PromptVersion]:
    return [load_prompt_version(version) for version in PROMPT_METADATA]
