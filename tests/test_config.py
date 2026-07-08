from ava import config


def test_config_paths_and_models():
    assert config.CODER_MODEL == "qwen2.5-coder:7b"
    assert config.VISION_MODEL == "qwen2.5vl:7b"
    assert config.DB_PATH.name == "memory.db"
