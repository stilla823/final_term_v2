"""Every piece of interface text, in Korean (ko) and English (en). Plain Python, no Streamlit.

Use t(lang, key, **values). Texts in the data files (demo.json, templates.json,
camera_grammar.json) are written as {"ko": ..., "en": ...} and read with pick().
"""
from __future__ import annotations

LANGS = ("ko", "en")
LANG_LABELS = {"ko": "한국어", "en": "English"}
# The same in both languages, so it can always be found. ":material/language:" is Streamlit's
# globe icon (the one on the Apple fn / globe key).
LANGUAGE_BUTTON = ":material/language: Language"
DEFAULT = "ko"

TEXT = {
    # ---------------------------------------------------------------- page
    "app_caption": {
        "ko": "짧은 대사 장면을 넣으면, 카메라를 어디에 어떻게 둘지 정한 3컷 그림 콘티(스토리보드)를 만들어 줘요.",
        "en": "Type a short dialogue scene and get a 3-picture plan (storyboard) that shows where to put the camera, and why.",
    },
    "input_title": {"ko": "장면 입력", "en": "Your scene"},
    "load_sample": {"ko": "예시 불러오기", "en": "Load the sample"},
    "live_toggle": {"ko": "라이브 AI 모드 (내 컴퓨터의 AI 모델)", "en": "Live AI mode (an AI model on your computer)"},
    "live_toggle_help": {
        "ko": "‘스토리보드 만들기’를 누르면 적용돼요. 끄면 데모 모드예요.",
        "en": "It takes effect when you press “Make storyboard”. Off means demo mode.",
    },
    "cast": {"ko": "등장인물 수", "en": "Number of characters"},
    "cast_n": {"ko": "{n}명", "en": "{n}"},
    "dialogue": {"ko": "대사", "en": "Dialogue"},
    "dialogue_placeholder": {"ko": "A: 안녕\nB: 응", "en": "A: Hi\nB: Hey"},
    "dialogue_help": {
        "ko": "한 줄에 한 마디씩 “A: 대사” 또는 “B: 대사”처럼 적어요.",
        "en": "Write one line per turn, like “A: line” or “B: line”.",
    },
    "dialogue_caption": {
        "ko": "한 줄에 한 마디씩 “A: 대사”처럼 적어요. 1명 장면은 A만, 2명 장면은 A와 B를 쓸 수 있어요. 저작권이 있거나 개인적인 대본은 붙여 넣지 마세요.",
        "en": "Write one line per turn, like “A: line”. A 1-person scene uses only A; a 2-person scene uses A and B. Please do not paste copyrighted or private scripts.",
    },
    "location": {"ko": "장소", "en": "Place"},
    "location_help": {
        "ko": "장면이 실내에서 일어나는지, 실외에서 일어나는지 골라 주세요.",
        "en": "Is the scene inside or outside?",
    },
    "intention": {"ko": "연출 의도 (이 장면에서 보여 주고 싶은 마음)", "en": "Directing intention (the feeling you want to show)"},
    "intention_help": {"ko": "한 문장으로 적어 주세요. 선택 사항이에요.", "en": "One sentence. Optional."},
    "intention_placeholder": {
        "ko": "B는 같이 가고 싶지만 붙잡지 못한다.",
        "en": "B wants to go along, but can't ask A to stay.",
    },
    "make": {"ko": "스토리보드 만들기", "en": "Make storyboard"},
    "angle_guide": {"ko": "카메라 높이(앵글) 한눈에 보기", "en": "Camera heights (angles) at a glance"},
    "board_title": {"ko": "스토리보드", "en": "Storyboard"},
    "spinner_live": {"ko": "스토리보드를 만드는 중…", "en": "Making the storyboard…"},
    "spinner_demo": {"ko": "확인하는 중…", "en": "Checking…"},
    "empty_board": {
        "ko": "왼쪽에 장면을 적고 ‘스토리보드 만들기’를 누르면 그림 3장이 여기에 나와요. 처음이라면 ‘예시 불러오기’를 눌러 보세요.",
        "en": "Write a scene on the left and press “Make storyboard”. Three pictures appear here. New here? Press “Load the sample”.",
    },
    "input_changed": {
        "ko": "입력이 바뀌었어요. ‘스토리보드 만들기’를 다시 눌러 주세요.",
        "en": "Your input changed. Press “Make storyboard” again.",
    },
    "fix_left": {
        "ko": "왼쪽 안내에 따라 대사를 고친 뒤 다시 눌러 주세요.",
        "en": "Fix the dialogue as the message on the left says, then press the button again.",
    },
    "demo_custom": {
        "ko": "데모 모드에서는 저장된 예시 장면만 보여 줄 수 있어요. 직접 쓴 장면으로 만들려면 라이브 AI 모드가 필요해요.",
        "en": "Demo mode can only show the saved sample scene. To use your own scene, you need live AI mode.",
    },
    "reload_sample": {"ko": "예시 다시 불러오기", "en": "Load the sample again"},
    "retry": {"ko": "다시 시도", "en": "Try again"},
    "details": {"ko": "자세한 원인", "en": "Details"},
    "live_help_title": {"ko": "라이브 모드 설정 방법", "en": "How to set up live mode"},
    "sketch_problem": {
        "ko": "손그림 효과를 쓰지 못해 기본 그림으로 보여 드려요. ({reason})",
        "en": "The hand-drawn look is not available, so plain drawings are shown. ({reason})",
    },
    "sketch_missing": {
        "ko": "rough_bundle.py가 없거나 내용이 원본과 달라요.",
        "en": "rough_bundle.py is missing or was changed.",
    },
    "suggest_title": {"ko": "더 해 볼 만한 연출 제안", "en": "Extra ideas to try"},
    "suggest_caption": {
        "ko": "원래 대본과는 별개인 선택 사항이에요. 스토리보드에 자동으로 넣지 않았어요.",
        "en": "These are optional and separate from your script. They are not added to the storyboard.",
    },
    "footer": {
        "ko": "예시 장면, 구도, 앵글 설명은 이 프로젝트를 위해 직접 만들었어요. 그림은 코드로 그린 도식이며 AI가 만든 이미지가 아니에요.",
        "en": "The sample scene, shot types and angle notes were written for this project. The pictures are drawn by code, not made by AI.",
    },
    "footer_rough": {
        "ko": " 손그림 느낌은 Rough.js(MIT 라이선스)로 그렸어요.",
        "en": " The hand-drawn look comes from Rough.js (MIT License).",
    },
    # ---------------------------------------------------------------- badges
    "mode_demo": {"ko": "현재 모드: 데모 모드", "en": "Mode: demo"},
    "mode_live": {"ko": "현재 모드: 라이브 AI 모드", "en": "Mode: live AI"},
    "result_demo": {"ko": "데모 모드 · 저장된 예시 결과", "en": "DEMO MODE · saved sample result"},
    "result_live": {"ko": "라이브 AI 모드 · {model}", "en": "Live AI mode · {model}"},
    "model": {"ko": "모델", "en": "model"},
    # ---------------------------------------------------------------- shot card
    "shot": {"ko": "샷 {n}", "en": "Shot {n}"},
    "f_size": {"ko": "얼마나 가까이 찍나요 (샷 크기)", "en": "How close (shot size)"},
    "f_angle": {"ko": "카메라 높이 (앵글)", "en": "Camera height (angle)"},
    "f_camera": {"ko": "카메라 위치", "en": "Where the camera is"},
    "f_place": {"ko": "인물 위치와 행동", "en": "Where people stand and what they do"},
    "f_hints": {"ko": "동작과 눈길 (그림의 빨간 화살표)", "en": "Pose and where they look (red arrows)"},
    "f_dialogue": {"ko": "대사", "en": "Dialogue"},
    "f_acting": {"ko": "연기 메모", "en": "Acting note"},
    "f_reason": {"ko": "이렇게 찍는 이유", "en": "Why this shot"},
    "no_dialogue": {"ko": "대사 없음", "en": "No dialogue"},
    "focus": {"ko": " ({who}를 기준으로)", "en": " (on {who})"},
    "side_caption": {"ko": "카메라 높이 (옆에서 본 모습)", "en": "Camera height (side view)"},
    "top_caption": {"ko": "사람과 카메라 자리 (위에서 본 모습)", "en": "People and camera (seen from above)"},
    "side_img": {"ko": "카메라 높이 그림", "en": "Camera height drawing"},
    "top_img": {"ko": "사람과 카메라 자리 그림", "en": "People and camera drawing"},
    "assumptions": {"ko": "이렇게 가정했어요", "en": "Assumed"},
    "sugg_before": {"ko": "장면 시작 전", "en": "Before the scene"},
    "sugg_after": {"ko": "장면 끝난 후", "en": "After the scene"},
    "sugg_action": {"ko": "행동 제안", "en": "Action idea"},
    "sugg_dialogue": {"ko": "대사 제안", "en": "Dialogue idea"},
    "sugg_effect": {"ko": "달라지는 점", "en": "What changes"},
    # ---------------------------------------------------------------- compare angles
    "compare_label": {"ko": "Compare angles · 다른 앵글과 비교", "en": "Compare angles"},
    "compare_help": {
        "ko": "같은 샷을 다른 카메라 높이로 다시 그려서, 추천 앵글과 나란히 보여 줘요.",
        "en": "Redraws the same shot from another camera height, next to the suggested one.",
    },
    "compare_pick": {"ko": "비교할 앵글", "en": "Angle to compare"},
    "compare_note": {
        "ko": "다른 앵글이 틀린 것은 아니에요. 다른 느낌을 줄 뿐이에요. ‘이렇게 찍는 이유’는 추천 앵글에서 설명하고 있어요.",
        "en": "Other angles are not wrong. They give a different feeling. “Why this shot” is explained for the suggested angle.",
    },
    "suggested": {"ko": "추천", "en": "Suggested"},
    "other": {"ko": "다른 앵글", "en": "Other"},
    "compare_img": {"ko": "앵글 비교 그림", "en": "Angle comparison"},
    # ---------------------------------------------------------------- drawings
    "empty_place": {"ko": "빈 자리", "en": "empty place"},
    "door": {"ko": "문", "en": "door"},
    "eye_line": {"ko": "눈높이", "en": "eye level"},
}

LOCATIONS = {
    "indoor": {"ko": "실내", "en": "Indoors"},
    "outdoor": {"ko": "실외", "en": "Outdoors"},
}

GAZE = {
    "partner": {"ko": "상대를 본다", "en": "looks at the other person"},
    "door": {"ko": "문 쪽을 본다", "en": "looks at the door"},
    "away": {"ko": "눈길을 돌린다", "en": "looks away"},
    "down": {"ko": "아래를 본다", "en": "looks down"},
}

ACTIONS = {
    "stand": {"ko": "가만히 서 있다", "en": "stands still"},
    "hold_door": {"ko": "문을 잡는다", "en": "holds the door"},
    "reach_out": {"ko": "손을 뻗는다", "en": "reaches out"},
    "hug_self": {"ko": "팔을 모은다", "en": "pulls the arms in"},
    "turn_away": {"ko": "몸을 돌린다", "en": "turns away"},
    "head_down": {"ko": "고개를 숙인다", "en": "lowers the head"},
    "walk_away": {"ko": "걸어 나간다", "en": "walks away"},
}


def norm(lang) -> str:
    return lang if lang in LANGS else DEFAULT


def t(lang: str, key: str, **values) -> str:
    text = TEXT[key][norm(lang)]
    return text.format(**values) if values else text


def pick(value, lang: str):
    """A {"ko": ..., "en": ...} value in one language. Anything else is returned unchanged."""
    if isinstance(value, dict) and set(value) == set(LANGS):
        return value[norm(lang)]
    return value


def localize(data, lang: str):
    """Copy of a JSON-like value with every {"ko", "en"} pair replaced by one language."""
    if isinstance(data, dict):
        if set(data) == set(LANGS):
            return data[norm(lang)]
        return {k: localize(v, lang) for k, v in data.items()}
    if isinstance(data, list):
        return [localize(v, lang) for v in data]
    return data


def name_with_term(entry: dict, lang: str) -> str:
    """Plain name first, the film term in brackets: "위에서 내려다보기 (하이 앵글)"."""
    return f'{pick(entry["name"], lang)} ({pick(entry["term"], lang)})'
