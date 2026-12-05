"""Decides what the page should show. Plain Python so every branch can be tested.

app.py only draws what this module returns.
"""
from __future__ import annotations

import json
from pathlib import Path

import i18n
import model_adapter
import scene

NOT_CONFIGURED = (
    "라이브 AI 모드는 내 컴퓨터에서 돌아가는 AI 모델이 있어야 쓸 수 있어요. "
    "지금은 모델 설정이 없어서 만들지 못했어요. 아래 ‘라이브 모드 설정 방법’을 보거나 예시 데모를 불러오세요."
)
NOT_CONFIGURED_EN = (
    "Live AI mode needs an AI model running on your computer. "
    "No model is set up, so nothing was made. See “How to set up live mode” below, or load the sample demo."
)

LIVE_SETUP_HELP = """라이브 모드는 **내 컴퓨터에서 돌아가는 AI 모델**이 있어야 쓸 수 있어요. 처음 한 번만 설정하면 돼요.

1. [ollama.com](https://ollama.com)에서 Ollama를 설치하고 실행해요.
2. 터미널(Windows는 PowerShell)에서 모델을 내려받아요. 아래 모델 이름은 예시예요. 쓰기 전에 모델의 라이선스와 한국어 성능을 직접 확인하세요.

   `ollama pull qwen3:8b`
3. **앱을 실행할 같은 터미널에서** 주소와 모델 이름을 설정해요.

   macOS / Linux:

   `export BTL_LLM_ENDPOINT=http://localhost:11434/v1/chat/completions`

   `export BTL_LLM_MODEL=qwen3:8b`

   Windows PowerShell:

   `$env:BTL_LLM_ENDPOINT = "http://localhost:11434/v1/chat/completions"`

   `$env:BTL_LLM_MODEL = "qwen3:8b"`
4. 같은 터미널에서 `streamlit run app.py`를 다시 실행하고, 라이브 AI 모드를 켠 뒤 ‘스토리보드 만들기’를 눌러요.

설정하지 않아도 ‘예시 불러오기’로 데모 모드는 쓸 수 있어요."""

LIVE_SETUP_HELP_EN = """Live mode needs **an AI model running on your computer**. You only set it up once.

1. Install and start Ollama from [ollama.com](https://ollama.com).
2. In a terminal (PowerShell on Windows), download a model. The model name below is only an example. Check the model's license and how well it writes your language before you use it.

   `ollama pull qwen3:8b`
3. **In the same terminal you will start the app from**, set the address and the model name.

   macOS / Linux:

   `export BTL_LLM_ENDPOINT=http://localhost:11434/v1/chat/completions`

   `export BTL_LLM_MODEL=qwen3:8b`

   Windows PowerShell:

   `$env:BTL_LLM_ENDPOINT = "http://localhost:11434/v1/chat/completions"`

   `$env:BTL_LLM_MODEL = "qwen3:8b"`
4. In that terminal, run `streamlit run app.py` again, turn on live AI mode and press “Make storyboard”.

Without this setup you can still use demo mode with “Load the sample”."""

BAD_FORMAT = "스토리보드를 만들지 못했어요. 모델 응답이 형식에 맞지 않았어요. 다시 시도하거나 예시 데모를 불러오세요."
BAD_FORMAT_EN = "The storyboard could not be made. The model's reply was not in the right format. Try again or load the sample demo."

MESSAGES = {
    "not_configured": {"ko": NOT_CONFIGURED, "en": NOT_CONFIGURED_EN},
    "live_help": {"ko": LIVE_SETUP_HELP, "en": LIVE_SETUP_HELP_EN},
    "bad_format": {"ko": BAD_FORMAT, "en": BAD_FORMAT_EN},
}


def message(key: str, lang: str = "ko") -> str:
    return MESSAGES[key][i18n.norm(lang)]


def load_catalogs(data_dir: Path) -> dict:
    read = lambda name: json.loads((data_dir / name).read_text(encoding="utf-8"))
    demo, templates, grammar = read("demo.json"), read("templates.json"), read("camera_grammar.json")
    return {
        "demo": demo,
        "templates": {t["id"]: t for t in templates["templates"]},
        "angles": {a["id"]: a for a in grammar["angles"]},
        "angle_order": [a["id"] for a in grammar["angles"]],
        "disclaimer": grammar["disclaimer"],
    }


def sample(catalogs: dict, lang: str = "ko") -> dict:
    """The sample scene in one language."""
    return catalogs["demo"]["sample"][i18n.norm(lang)]


def sample_snapshot(catalogs: dict, lang: str = "ko") -> tuple:
    s = sample(catalogs, lang)
    return scene.snapshot(s["cast_count"], s["dialogue"], s["location"], s["intention"])


def sample_language(snap: tuple, catalogs: dict):
    """Which language's sample the form holds ("ko" or "en"), or None if it is not the sample."""
    return next((lang for lang in i18n.LANGS if snap == sample_snapshot(catalogs, lang)), None)


def make_output(cast_count, dialogue, location, intention, live, catalogs,
                load_config=model_adapter.load_config, generate=model_adapter.generate, lang: str = "ko") -> dict:
    """Return an output dict. `kind` is one of: invalid, demo_custom, live_error, live_invalid, result.

    For the demo, "data" keeps both languages ({"ko", "en"} pairs); the page shows it with
    i18n.localize(data, lang), so switching the language never needs a new result."""
    lang = i18n.norm(lang)
    snap = scene.snapshot(cast_count, dialogue, location, intention)
    lines, errors = scene.parse_dialogue(dialogue, cast_count, lang)
    if errors:
        return {"kind": "invalid", "errors": errors, "snapshot": snap}

    cast = scene.cast_for(cast_count)

    if not live:
        if sample_language(snap, catalogs) is None:
            # Never show the saved storyboard as if it were made for edited input.
            return {"kind": "demo_custom", "snapshot": snap}
        return {"kind": "result", "mode": "demo", "model": None, "snapshot": snap,
                "data": catalogs["demo"]["result"], "lines": lines}

    config = load_config()
    if config is None:
        return {"kind": "live_error", "message": message("not_configured", lang), "snapshot": snap}
    try:
        data = generate(config, lines, cast, location, intention, catalogs["templates"], catalogs["angles"], lang=lang)
    except model_adapter.LiveModelError as error:
        return {"kind": "live_error", "message": str(error), "snapshot": snap}
    problems = scene.validate_model_output(data, lines, cast, catalogs["templates"], catalogs["angles"], lang)
    if problems:
        return {"kind": "live_invalid", "message": message("bad_format", lang), "problems": problems, "snapshot": snap}
    return {"kind": "result", "mode": "live", "model": config.model, "snapshot": snap,
            "data": data, "lines": lines}
