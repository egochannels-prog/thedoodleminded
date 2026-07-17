import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def load_channel_config() -> dict:
    with open(ROOT / "config" / "channel.yaml") as f:
        return yaml.safe_load(f)


def env(key: str, default: str = "") -> str:
    return os.getenv(key, default)


def output_dir() -> Path:
    p = ROOT / "output"
    p.mkdir(exist_ok=True)
    return p
