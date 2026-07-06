from pathlib import Path

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"


def load_prompt(agent: str, version: str = "v1") -> str:
    path = PROMPT_DIR / agent / f"{version}.md"
    with path.open("r", encoding="utf-8") as file:
        return file.read()
