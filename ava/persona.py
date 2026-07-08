from ava import config


def load_persona(path=config.PERSONA_PATH) -> str:
    return path.read_text()


def build_system_prompt(persona_text: str, facts: list[str]) -> str:
    block = "\n".join(f"- {f}" for f in facts) if facts else "(no saved memories yet)"
    return persona_text.replace("{MEMORY}", block)
