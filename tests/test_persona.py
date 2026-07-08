from ava.persona import build_system_prompt, load_persona


def test_build_with_facts():
    p = "Hello\nMEMORY:\n{MEMORY}"
    out = build_system_prompt(p, ["Prefers Python", "Works evenings"])
    assert "- Prefers Python\n- Works evenings" in out
    assert "{MEMORY}" not in out


def test_build_empty():
    assert "(no saved memories yet)" in build_system_prompt("{MEMORY}", [])


def test_load_persona_default():
    assert "Ava" in load_persona()
