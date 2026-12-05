"""Checks for everything that does not need Streamlit.

Run with:  python tests/test_checks.py      (or: python -m pytest tests)
"""
import base64
import copy
import hashlib
import shutil
import subprocess
import tempfile
import json
import py_compile
import re
import sys
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import cards  # noqa: E402
import i18n  # noqa: E402
import model_adapter  # noqa: E402
import pipeline  # noqa: E402
import scene  # noqa: E402
import sketch  # noqa: E402
import storyboard  # noqa: E402

CAT = pipeline.load_catalogs(ROOT / "data")
SAMPLE = pipeline.sample(CAT, "ko")
SAMPLE_EN = pipeline.sample(CAT, "en")
DEMO_RAW = CAT["demo"]["result"]                 # both languages, as stored in demo.json
DEMO = i18n.localize(DEMO_RAW, "ko")             # what the Korean page shows
DEMO_EN = i18n.localize(DEMO_RAW, "en")
CONFIG = model_adapter.LiveConfig("http://localhost:1/v1/chat/completions", "stub-model")


def sample_lines():
    lines, errors = scene.parse_dialogue(SAMPLE["dialogue"], 2)
    assert errors == []
    return lines


# ------------------------------------------------------------ dialogue input

def test_sample_parses_and_keeps_text_exactly():
    lines = sample_lines()
    assert [l.id for l in lines] == ["L1", "L2"]
    assert lines[0].raw == "A: 너도 같이 갈래?"
    assert lines[1].raw == "B: 괜찮아. 먼저 가."


def test_empty_dialogue():
    for blank in ("", "   \n  \n"):
        lines, errors = scene.parse_dialogue(blank, 2)
        assert lines == [] and len(errors) == 1 and "대사를 입력" in errors[0]


def test_missing_speaker_label_names_the_line():
    _, errors = scene.parse_dialogue("A: 안녕\n다음에 보자", 2)
    assert len(errors) == 1 and "2번째 줄" in errors[0] and "말하는 사람 표시가 없어요" in errors[0]


def test_speaker_outside_cast_two_characters():
    _, errors = scene.parse_dialogue("A: 안녕\nC: 나도 있어", 2)
    assert len(errors) == 1
    assert "2번째 줄" in errors[0] and "C는 이 장면에 없는 사람" in errors[0] and "A와 B만" in errors[0]


def test_speaker_b_not_allowed_in_one_character_scene():
    _, errors = scene.parse_dialogue("A: 안녕\nB: 응", 1)
    assert len(errors) == 1 and "2번째 줄" in errors[0] and "A만" in errors[0]


def test_one_character_scene_ok():
    lines, errors = scene.parse_dialogue("A: 혼잣말\nA: 또 혼잣말", 1)
    assert errors == [] and len(lines) == 2


def test_two_character_scene_with_silent_b_is_allowed():
    lines, errors = scene.parse_dialogue("A: 거기 있어?\nA: 대답 좀 해 줘.", 2)
    assert errors == [] and {l.speaker for l in lines} == {"A"}


def test_every_bad_line_is_reported_with_its_own_number():
    _, errors = scene.parse_dialogue("A: 안녕\n안녕\nC: 응\nB:", 2)
    assert len(errors) == 3
    assert "2번째 줄" in errors[0] and "3번째 줄" in errors[1] and "4번째 줄" in errors[2]


def test_blank_lines_are_skipped_but_numbers_stay_true():
    _, errors = scene.parse_dialogue("A: 안녕\n\n\nC: 응", 2)
    assert "4번째 줄" in errors[0]


def test_lowercase_and_fullwidth_colon_accepted_text_kept():
    lines, errors = scene.parse_dialogue("a：안녕: 반가워", 2)
    assert errors == [] and lines[0].speaker == "A" and lines[0].text == "안녕: 반가워"


def test_snapshot_ignores_whitespace_only_changes():
    a = scene.snapshot(2, "A: 안녕\nB: 응", " 복도 ", "")
    b = scene.snapshot(2, "A: 안녕  \r\n\nB: 응\n", "복도", "  ")
    assert a == b
    assert a != scene.snapshot(2, "A: 안녕\nB: 응!", "복도", "")
    assert a != scene.snapshot(1, "A: 안녕\nB: 응", "복도", "")


# ------------------------------------------------------------ saved demo

def test_saved_demo_is_valid_and_matches_the_brief():
    lines = sample_lines()
    assert scene.validate_model_output(DEMO, lines, ["A", "B"], CAT["templates"], CAT["angles"]) == []
    shots = DEMO["shots"]
    assert [s["template_id"] for s in shots] == ["medium_two_shot", "ots_close_up", "wide_empty_space"]
    assert [s["dialogue_line_ids"] for s in shots] == [["L1"], ["L2"], []]   # last shot is silent
    assert "“괜찮아.” 다음에 잠깐 멈추고" in shots[1]["acting_note"]
    assert DEMO["suggestions"]["before"]["kind"] == "action"
    assert "같이 가고 싶었는데." in DEMO["suggestions"]["after"]["text"]


def test_demo_angles_follow_the_directing_intention():
    angles = [s["angle_id"] for s in DEMO["shots"]]
    assert angles == ["eye_level", "high", "high"]      # equal, then B looks small and anxious
    assert DEMO["shots"][1]["angle_focus"] == "B"


def test_dialogue_comes_from_the_users_input():
    lines = sample_lines()
    shown = [[l.raw for l in scene.dialogue_for_shot(s, lines)] for s in DEMO["shots"]]
    assert shown == [["A: 너도 같이 갈래?"], ["B: 괜찮아. 먼저 가."], []]


# ------------------------------------------------------------ model output validation

def check(mutate):
    data = copy.deepcopy(DEMO)
    mutate(data)
    return scene.validate_model_output(data, sample_lines(), ["A", "B"], CAT["templates"], CAT["angles"])


def test_validation_rejects_wrong_shot_count():
    assert check(lambda d: d["shots"].pop())
    assert check(lambda d: d["shots"].append(copy.deepcopy(d["shots"][0])))


def test_validation_rejects_unknown_ids():
    assert check(lambda d: d["shots"][0].update(template_id="nope"))
    assert check(lambda d: d["shots"][0].update(angle_id="dutch"))
    assert check(lambda d: d["shots"][0].update(roles={"C": "left", "A": "right"}))
    assert check(lambda d: d["shots"][0].update(angle_focus="C"))
    assert check(lambda d: d["shots"][0].update(roles={"B": "figure", "A": "right"}))
    assert check(lambda d: d["shots"][0].update(roles={"B": "left"}))   # required role missing


def test_validation_rejects_bad_dialogue_references():
    assert check(lambda d: d["shots"][0].update(dialogue_line_ids=[]))                  # line dropped
    assert check(lambda d: d["shots"][2].update(dialogue_line_ids=["L2"]))              # line used twice
    assert check(lambda d: (d["shots"][0].update(dialogue_line_ids=["L2"]),
                            d["shots"][1].update(dialogue_line_ids=["L1"])))            # order swapped
    assert check(lambda d: d["shots"][0].update(dialogue_line_ids=["L1", "L9"]))        # unknown line


def test_validation_rejects_missing_text_and_suggestions():
    assert check(lambda d: d["shots"][1].update(acting_note=" "))
    assert check(lambda d: d["suggestions"].pop("after"))
    assert check(lambda d: d["suggestions"]["before"].update(kind="poem"))
    assert scene.validate_model_output("nope", sample_lines(), ["A", "B"], CAT["templates"], CAT["angles"])


# ------------------------------------------------------------ what the page shows

def make(cast, dialogue, location, intention, live=False, **kw):
    return pipeline.make_output(cast, dialogue, location, intention, live, CAT, **kw)


def sample_args():
    return (SAMPLE["cast_count"], SAMPLE["dialogue"], SAMPLE["location"], SAMPLE["intention"])


def test_demo_mode_shows_saved_result_for_the_unchanged_sample():
    out = make(*sample_args())
    assert out["kind"] == "result" and out["mode"] == "demo" and out["data"] is DEMO_RAW
    assert i18n.localize(out["data"], "ko") == DEMO
    assert "데모 모드 · 저장된 예시 결과" in cards.result_badge("demo")


def test_demo_mode_never_returns_saved_result_for_edited_input():
    cast, dialogue, location, intention = sample_args()
    for edited in (
        (cast, dialogue.replace("갈래", "갈래요"), location, intention),
        (cast, dialogue, "outdoor", intention),
        (cast, dialogue, location, "A가 화가 났다."),
        (1, "A: 너도 같이 갈래?", location, intention),
    ):
        out = make(*edited)
        assert out["kind"] == "demo_custom" and "data" not in out, edited


def test_invalid_input_is_stopped_before_anything_is_generated():
    called = []
    out = make(2, "A: 안녕\nC: 응", "", "", live=True, generate=lambda *a, **k: called.append(1))
    assert out["kind"] == "invalid" and called == []


def test_live_mode_without_config_offers_the_demo():
    out = make(*sample_args(), live=True, load_config=lambda: None)
    assert out["kind"] == "live_error" and "예시 데모" in out["message"]


def test_live_mode_with_valid_stub_output():
    out = make(*sample_args(), live=True, load_config=lambda: CONFIG,
               generate=lambda *a, **k: copy.deepcopy(DEMO))
    assert out["kind"] == "result" and out["mode"] == "live" and out["model"] == "stub-model"


def test_live_mode_with_invalid_stub_output():
    bad = copy.deepcopy(DEMO)
    bad["shots"].pop()
    out = make(*sample_args(), live=True, load_config=lambda: CONFIG, generate=lambda *a, **k: bad)
    assert out["kind"] == "live_invalid" and out["problems"] and "다시 시도" in out["message"]
    assert "data" not in out


def test_live_mode_server_down():
    def boom(*a, **k):
        raise model_adapter.LiveModelError("라이브 AI 모드에 연결할 수 없습니다.")
    out = make(*sample_args(), live=True, load_config=lambda: CONFIG, generate=boom)
    assert out["kind"] == "live_error" and "연결할 수 없습니다" in out["message"]


# ------------------------------------------------------------ adapter

def reply(content):
    return {"choices": [{"message": {"content": content}}]}


def run_generate(post):
    return model_adapter.generate(CONFIG, sample_lines(), ["A", "B"], "indoor", "의도",
                                  CAT["templates"], CAT["angles"], post=post)


def test_config_comes_from_environment_only():
    assert model_adapter.load_config({}) is None
    assert model_adapter.load_config({"BTL_LLM_ENDPOINT": "http://x"}) is None
    cfg = model_adapter.load_config({"BTL_LLM_ENDPOINT": "http://x", "BTL_LLM_MODEL": "m", "BTL_LLM_TIMEOUT": "5"})
    assert (cfg.endpoint, cfg.model, cfg.timeout) == ("http://x", "m", 5.0)


def test_prompt_contains_the_brief_and_the_catalogs():
    sent = {}
    run_generate(lambda url, payload, timeout: (sent.update(payload), reply(json.dumps(DEMO)))[1])
    system, user = sent["messages"][0]["content"], sent["messages"][1]["content"]
    assert system.startswith("Turn the input scene into exactly three filmable shots.")
    assert "supplied dialogue line IDs" in system and "camera angle" in system
    scene_in = json.loads(user)
    assert [l["id"] for l in scene_in["dialogue_lines"]] == ["L1", "L2"]
    assert {t["id"] for t in scene_in["composition_templates"]} == set(CAT["templates"])
    assert {a["id"] for a in scene_in["camera_angles"]} == {"low", "eye_level", "high"}
    assert scene_in["location"] == "indoor"
    assert sent["model"] == "stub-model"


def test_json_is_extracted_from_fenced_or_chatty_replies():
    body = json.dumps(DEMO, ensure_ascii=False)
    assert run_generate(lambda *a: reply(body)) == DEMO
    assert run_generate(lambda *a: reply("```json\n" + body + "\n```")) == DEMO
    assert run_generate(lambda *a: reply("네, 여기 있어요.\n" + body + "\n끝")) == DEMO
    # reasoning models put their thoughts (which may contain braces) before the answer
    assert run_generate(lambda *a: reply("<think>{안 된다} 생각 중\n</think>\n" + body)) == DEMO


def test_adapter_errors_are_user_facing():
    def expect(post, text):
        try:
            run_generate(post)
        except model_adapter.LiveModelError as error:
            assert text in str(error), str(error)
        else:
            raise AssertionError("expected LiveModelError")

    def refused(*a):
        raise urllib.error.URLError("refused")

    def http500(*a):
        raise urllib.error.HTTPError("http://x", 500, "err", {}, None)

    def not_json(*a):
        raise ValueError("bad body")

    expect(refused, "연결할 수 없어요")
    expect(http500, "오류(500)")
    expect(not_json, "읽지 못했어요")
    expect(lambda *a: {"unexpected": 1}, "형식을 읽지 못했어요")
    expect(lambda *a: reply("그냥 문장입니다"), "JSON")


# ------------------------------------------------------------ renderer and cards

def test_every_template_and_angle_draws_well_formed_distinct_svg():
    seen = set()
    cases = [("medium_two_shot", {"B": "left", "A": "right"}, ["door"]),
             ("ots_close_up", {"B": "subject", "A": "foreground"}, []),
             ("wide_empty_space", {"B": "figure", "A": "absent"}, []),
             ("wide_empty_space", {"A": "figure"}, []),
             ("single_medium", {"A": "figure"}, [])]
    for template, roles, props in cases:
        per_angle = []
        for angle in storyboard.ANGLE_IDS:
            svg = storyboard.render_panel(template, angle, roles, props)
            ET.fromstring(svg)                          # raises if malformed
            per_angle.append(svg)
        assert len(set(per_angle)) == 3, template        # the angle changes the picture
        seen.update(per_angle)
    for angle in storyboard.ANGLE_IDS:
        ET.fromstring(storyboard.angle_diagram(angle))
    assert len(seen) == 15


def test_demo_panels_are_three_different_pictures():
    svgs = [storyboard.render_panel(s["template_id"], s["angle_id"], s["roles"], s.get("props", ())) for s in DEMO["shots"]]
    assert len(set(svgs)) == 3
    assert "빈 자리" in svgs[2] and "빈 자리" not in svgs[0]


def test_unknown_ids_raise():
    for call in (lambda: storyboard.render_panel("x", "low", {}), lambda: storyboard.render_panel("medium_two_shot", "x", {})):
        try:
            call()
        except ValueError:
            continue
        raise AssertionError("expected ValueError")


def render_cards(lines):
    out = []
    for i, shot in enumerate(DEMO["shots"], start=1):
        out.append(cards.shot_card(i, shot, CAT["templates"][shot["template_id"]], CAT["angles"][shot["angle_id"]],
                                   scene.dialogue_for_shot(shot, lines)))
    return out


def test_cards_show_dialogue_exactly_and_last_shot_silent():
    html = render_cards(sample_lines())
    assert len(html) == 3
    assert "A: 너도 같이 갈래?" in html[0] and "B: 괜찮아. 먼저 가." in html[1]
    assert "대사 없음" in html[2] and "대사 없음" not in html[0] + html[1]
    for h in html:                                       # all seven parts plus the angle
        for key in ("f_size", "f_angle", "f_camera", "f_place", "f_dialogue", "f_acting", "f_reason"):
            assert f"<dt>{cards.esc(i18n.t('ko', key))}</dt>" in h, key
    assert not re.search(r"\n\s*\n", "".join(html))      # blank lines would break Markdown HTML blocks


def test_user_text_is_escaped():
    lines, _ = scene.parse_dialogue('A: <script>alert(1)</script> & "인용"\nB: ok', 2)
    shot = {**DEMO["shots"][0], "dialogue_line_ids": ["L1", "L2"], "reason": "<b>x</b>"}
    h = cards.shot_card(1, shot, CAT["templates"]["medium_two_shot"], CAT["angles"]["eye_level"],
                        scene.dialogue_for_shot(shot, lines))
    assert "<script>" not in h and "&lt;script&gt;" in h and "<b>x</b>" not in h


def test_svg_images_decode_back_to_valid_svg():
    h = cards.svg_img(storyboard.render_panel("single_medium", "low", {"A": "figure"}), 'alt "x"')
    data = re.search(r"base64,([^\"]+)", h).group(1)
    ET.fromstring(base64.b64decode(data).decode("utf-8"))
    assert "&quot;" in h


def test_suggestions_are_a_separate_block_with_effects():
    h = cards.suggestions_html(DEMO["suggestions"])
    assert "장면 시작 전" in h and "장면 끝난 후" in h and h.count("달라지는 점") == 2
    assert "행동 제안" in h and "대사 제안" in h


def test_angle_comparison_lives_under_each_card_and_suggestions_and_angle_guide_stay():
    # The old whole-storyboard comparison stays removed. Comparing now happens per shot (Compare angles).
    assert not hasattr(cards, "compare_html")
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "show_compare(index, shot, template)" in source
    assert 't(lang, "suggest_title")' in source and "angle_guide_html" in source


def test_location_is_a_two_choice_select_box():
    assert scene.LOCATIONS == {"indoor": "실내", "outdoor": "실외"}
    assert SAMPLE["location"] == "indoor"
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "st.selectbox(" in source and 'key="location"' in source
    assert '"location": "indoor"' in source                       # the form starts on a valid choice
    assert "실내" in DEMO["assumptions"][0]                         # the saved demo states its place assumption


def test_app_file_compiles_and_uses_required_labels():
    py_compile.compile(str(ROOT / "app.py"), doraise=True)
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    for key in ("input_title", "board_title", "suggest_title", "load_sample", "make", "location", "intention", "cast"):
        assert f't(lang, "{key}")' in source, key
    for key, ko in (("input_title", "장면 입력"), ("board_title", "스토리보드"), ("load_sample", "예시 불러오기"),
                    ("make", "스토리보드 만들기"), ("location", "장소"), ("cast", "등장인물 수")):
        assert i18n.t("ko", key) == ko
    assert "B는 같이 가고 싶지만 붙잡지 못한다." in i18n.t("ko", "intention_placeholder")


def test_all_inputs_are_inside_one_form_so_leaving_a_field_cannot_reset_it():
    import ast
    tree = ast.parse((ROOT / "app.py").read_text(encoding="utf-8"))

    def st_calls(node):
        return [n.func.attr for n in ast.walk(node)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and isinstance(n.func.value, ast.Name) and n.func.value.id == "st"]

    forms = [n for n in ast.walk(tree) if isinstance(n, ast.With)
             and any(isinstance(i.context_expr, ast.Call) and getattr(i.context_expr.func, "attr", "") == "form"
                     for i in n.items)]
    assert len(forms) == 1
    inside = st_calls(forms[0])
    # The Compare angles toggle and its radio only change what is shown under a finished card.
    # They do not touch the scene input, so they may sit outside the form (keys start with compare_).
    view_only = [n.func.attr for n in ast.walk(tree)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                 and any(k.arg == "key" and isinstance(k.value, ast.JoinedStr)
                         and str(getattr(k.value.values[0], "value", "")).startswith("compare_") for k in n.keywords)]
    assert sorted(view_only) == ["radio", "toggle"]
    for widget in ("text_area", "text_input", "radio", "toggle", "selectbox"):
        assert widget in inside, widget
    assert inside.count("form_submit_button") == 1         # one submit button, so Enter can never load the sample
    everything = st_calls(tree)
    for widget in ("text_area", "text_input", "toggle", "selectbox"):
        assert everything.count(widget) == inside.count(widget) + view_only.count(widget), f"{widget} used outside the form"


def test_live_setup_help_has_what_a_beginner_needs():
    text = pipeline.LIVE_SETUP_HELP
    for needed in ("ollama", "BTL_LLM_ENDPOINT", "BTL_LLM_MODEL", "같은 터미널", "streamlit run app.py", "라이선스"):
        assert needed in text, needed
    assert "예시 데모" in pipeline.NOT_CONFIGURED and "라이브 모드 설정 방법" in pipeline.NOT_CONFIGURED


# ------------------------------------------------------ Rough.js and the sketch page

def demo_shot(i):
    return DEMO["shots"][i]


def test_rough_js_is_embedded_in_a_python_file_and_matches_the_pinned_official_build():
    import rough_bundle

    code = rough_bundle.source()
    assert code is not None and hashlib.sha256(code.encode("utf-8")).hexdigest() == rough_bundle.SHA256
    assert "</script" not in code.lower() and "rough" in code
    assert sketch.rough_source() == code
    # The readable copy and the embedded copy are the same file.
    assert (ROOT / "vendor" / "rough" / "rough.js").read_text(encoding="utf-8") == code
    header = Path(rough_bundle.__file__).read_text(encoding="utf-8")[:2500]
    assert "Preet Shihn" in header and "Permission is hereby granted" in header and "github.com/rough-stuff/rough" in header
    assert "Preet Shihn" in rough_bundle.LICENSE_TEXT


def test_license_notices_are_present():
    license_text = (ROOT / "vendor" / "rough" / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in license_text and "Preet Shihn" in license_text
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    assert "Preet Shihn" in notices and "Permission is hereby granted" in notices and sketch.ROUGH_VERSION in notices
    readme = (ROOT / "vendor" / "rough" / "README.md").read_text(encoding="utf-8")
    assert sketch.ROUGH_SHA256 in readme and "github.com/rough-stuff/rough" in readme


def test_app_needs_no_files_besides_python_modules_and_data_json():
    """Everything the sketch page needs is inside .py files; nothing is read from vendor/ or fetched at run time."""
    for name in ("app.py", "cards.py", "sketch.py", "storyboard.py"):
        assert "vendor" not in (ROOT / name).read_text(encoding="utf-8"), name
    assert (ROOT / "requirements.txt").read_text(encoding="utf-8").split() == ["streamlit"]


def test_sketch_page_embeds_rough_notice_script_and_all_three_drawings():
    shot = demo_shot(0)
    panel, side, top = cards.panel_svgs(1, shot, CAT["templates"][shot["template_id"]], CAT["angles"][shot["angle_id"]])
    page = cards.shot_sketch_html(1, shot, CAT["templates"][shot["template_id"]], CAT["angles"][shot["angle_id"]])
    assert page.count("<svg") == 3 and panel in page and side in page and top in page
    assert "MIT License, Copyright (c) 2019 Preet Shihn" in page
    assert "rough.svg(" in page and "<script>" in page
    assert "https://" not in page.replace("https://github.com/rough-stuff/rough", "").replace("http://www.w3.org/2000/svg", "")


def test_sketch_page_without_rough_is_still_a_plain_drawing():
    plain = sketch.sketch_html("<svg data-seed='1'></svg>", "<svg></svg>", "<svg></svg>", "a", "b", use_rough=False)
    assert "<script" not in plain and "<svg" in plain


def test_sketch_page_falls_back_if_the_embedded_copy_is_damaged():
    import rough_bundle

    real = rough_bundle._DATA
    rough_bundle._DATA = ("YWxlcnQoMSk=",)          # "alert(1)": not the pinned file
    sketch.rough_source.cache_clear()
    try:
        assert sketch.rough_source() is None
        assert "<script" not in sketch.sketch_html("<svg></svg>", "<svg></svg>", "<svg></svg>", "a", "b")
        rough_bundle._DATA = ("not base64!!",)
        sketch.rough_source.cache_clear()
        assert sketch.rough_source() is None
    finally:
        rough_bundle._DATA = real
        sketch.rough_source.cache_clear()
    assert sketch.rough_source() is not None


def test_roughify_script_is_valid_javascript():
    node = shutil.which("node")
    if node is None:
        return  # the browser check covers this when node is not installed
    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "sketch.js"
        target.write_text(sketch.SCRIPT, encoding="utf-8")
        result = subprocess.run([node, "--check", str(target)], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr


def test_every_drawn_shape_is_marked_for_rough_and_uses_plain_svg_attributes():
    svg = storyboard.render_panel("medium_two_shot", "eye_level", {"B": "left", "A": "right"}, ["door"],
                                  gaze={"A": "partner", "B": "door"}, actions={"A": "hold_door"})
    root = ET.fromstring(svg)
    shapes = [e for e in root.iter() if e.tag.split("}")[1] in ("rect", "circle", "ellipse", "line", "polygon", "path")]
    marked = [e for e in shapes if "data-sk" in e.attrib]
    assert len(marked) >= 30 and len(marked) >= len(shapes) - 1     # only the paper rectangle is left plain
    assert all(e.get("data-sk") in ("bg", "s", "fine") for e in marked)
    assert root.get("data-seed", "").isdigit()
    assert svg == storyboard.render_panel("medium_two_shot", "eye_level", {"B": "left", "A": "right"}, ["door"],
                                          gaze={"A": "partner", "B": "door"}, actions={"A": "hold_door"})  # stable seed


# ------------------------------------------------- gaze, action, framing, placement

def test_gaze_and_action_change_the_drawing():
    roles = {"B": "left", "A": "right"}
    base = storyboard.render_panel("medium_two_shot", "eye_level", roles, ["door"])
    seen = {base}
    for gaze in ({"B": "door"}, {"B": "away"}, {"B": "down"}):
        seen.add(storyboard.render_panel("medium_two_shot", "eye_level", roles, ["door"], gaze=gaze))
    for action in scene.ACTIONS:
        seen.add(storyboard.render_panel("medium_two_shot", "eye_level", roles, ["door"], actions={"A": action}))
    assert len(seen) == 1 + 3 + len(scene.ACTIONS) - 1          # "stand" is the default pose, so it equals the base


def test_gaze_arrow_is_drawn_only_when_a_character_looks_at_something():
    arrow = f'stroke="{storyboard.ACCENT}"'
    one = storyboard.render_panel("single_medium", "eye_level", {"A": "figure"})      # alone: nothing to look at
    assert arrow not in one
    assert arrow in storyboard.render_panel("single_medium", "eye_level", {"A": "figure"}, gaze={"A": "away"})
    for shot in DEMO["shots"]:
        svg = storyboard.render_panel(shot["template_id"], shot["angle_id"], shot["roles"], shot.get("props", ()),
                                      gaze=shot.get("gaze"), actions=shot.get("actions"))
        assert arrow in svg, shot["template_id"]


def test_every_template_angle_gaze_and_action_combination_draws_valid_svg():
    templates = {
        "medium_two_shot": {"B": "left", "A": "right"}, "single_medium": {"A": "figure"},
        "ots_close_up": {"B": "subject", "A": "foreground"}, "wide_empty_space": {"B": "figure", "A": "absent"},
    }
    count = 0
    for template, roles in templates.items():
        for angle in storyboard.ANGLE_IDS:
            for gaze in list(scene.GAZE_TARGETS):
                for action in scene.ACTIONS:
                    who = next(c for c, r in roles.items() if r != "absent")
                    for props in ((), ("door",)):
                        ET.fromstring(storyboard.render_panel(template, angle, roles, props, gaze={who: gaze}, actions={who: action}))
                        ET.fromstring(storyboard.blocking_diagram(template, angle, roles, props, gaze={who: gaze}))
                        count += 1
    assert count == 4 * 3 * 4 * 7 * 2


def test_panel_names_the_framing_and_the_angle():
    svg = storyboard.render_panel("ots_close_up", "high", {"B": "subject", "A": "foreground"})
    assert "얼굴 가까이 · 위에서" in svg
    assert "멀리서 · 아래에서" in storyboard.render_panel("wide_empty_space", "low", {"A": "figure"})
    en = storyboard.render_panel("ots_close_up", "high", {"B": "subject", "A": "foreground"}, lang="en")
    assert "Close-up · From above" in en and "위에서" not in en


def test_plan_view_shows_placement_and_camera_and_marks_the_empty_spot():
    top = storyboard.blocking_diagram("wide_empty_space", "high", {"B": "figure", "A": "absent"}, gaze={"B": "partner"})
    assert ">B<" in top and ">A<" in top and 'stroke-dasharray="3 2"' in top
    door = storyboard.blocking_diagram("medium_two_shot", "eye_level", {"B": "left", "A": "right"}, ["door"])
    assert "문" in door and "문" not in storyboard.blocking_diagram("medium_two_shot", "eye_level", {"B": "left", "A": "right"})


def test_demo_shots_carry_gaze_and_actions_that_the_card_prints():
    lines = sample_lines()
    for shot in DEMO["shots"]:
        assert shot["gaze"] and shot["actions"]
    html_text = cards.shot_details_html(DEMO["shots"][0], CAT["templates"]["medium_two_shot"], CAT["angles"]["eye_level"],
                                        scene.dialogue_for_shot(DEMO["shots"][0], lines))
    assert "문을 잡는다" in html_text and "문 쪽을 본다" in html_text and "상대를 본다" in html_text
    third = cards.shot_details_html(DEMO["shots"][2], CAT["templates"]["wide_empty_space"], CAT["angles"]["high"], [])
    assert "<b>B</b>" in third and "<b>A</b>" not in third          # the absent character has no pose


def test_validation_checks_gaze_actions_and_props_when_present():
    lines, cast = sample_lines(), ["A", "B"]

    def problems(change):
        data = copy.deepcopy(DEMO)
        change(data["shots"][0])
        return scene.validate_model_output(data, lines, cast, CAT["templates"], CAT["angles"])

    assert problems(lambda s: None) == []
    assert problems(lambda s: (s.pop("gaze"), s.pop("actions"), s.pop("props"))) == []      # all optional
    assert any("gaze" in p for p in problems(lambda s: s.update(gaze={"A": "ceiling"})))
    assert any("actions" in p for p in problems(lambda s: s.update(actions={"A": "dance"})))
    assert any("gaze" in p for p in problems(lambda s: s.update(gaze={"C": "door"})))
    assert any("actions" in p for p in problems(lambda s: s.update(actions="stand")))
    assert any("props" in p for p in problems(lambda s: s.update(props="door")))


def test_prompt_lists_every_gaze_and_action_id_the_drawing_understands():
    for key in list(scene.GAZE_TARGETS) + list(scene.ACTIONS):
        assert key in model_adapter.FORMAT_NOTES, key
    assert '"gaze"' in model_adapter.FORMAT_NOTES and '"actions"' in model_adapter.FORMAT_NOTES


def test_fallback_card_still_contains_panel_diagrams_and_text():
    lines = sample_lines()
    html_text = "".join(render_cards(lines))
    assert html_text.count("data:image/svg+xml;base64,") >= 9      # panel + height + plan view for each of 3 shots
    assert "동작과 눈길" in html_text and "<script" not in html_text


def test_app_uses_the_component_and_keeps_the_plain_fallback():
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "components.html(" in source and "sketch.rough_source()" in source and "cards.shot_card(" in source
    py_compile.compile(str(ROOT / "app.py"), doraise=True)


# ------------------------------------------------------------ Compare angles

def test_demo_compare_texts_cover_exactly_the_other_two_angles():
    for shot in DEMO["shots"]:
        assert set(shot["compare"]) == set(cards.other_angles(shot, CAT["angle_order"]))
        assert all(text.strip() for text in shot["compare"].values())


def test_compare_field_is_optional_and_checked():
    lines = sample_lines()

    def problems(change):
        data = copy.deepcopy(DEMO)
        change(data["shots"][1])
        return scene.validate_model_output(data, lines, ["A", "B"], CAT["templates"], CAT["angles"])

    assert problems(lambda s: None) == []
    assert problems(lambda s: s.pop("compare")) == []
    assert any("compare" in p for p in problems(lambda s: s.update(compare="low")))
    assert any("compare" in p for p in problems(lambda s: s.update(compare={"dutch": "기울어진 앵글"})))
    assert any("compare" in p for p in problems(lambda s: s.update(compare={"high": "같은 앵글"})))
    assert any("compare" in p for p in problems(lambda s: s.update(compare={"low": "  "})))


def test_compare_draws_suggested_and_other_angle_for_every_shot():
    for i, shot in enumerate(DEMO["shots"], start=1):
        template = CAT["templates"][shot["template_id"]]
        for other in cards.other_angles(shot, CAT["angle_order"]):
            cols = cards.compare_columns(i, shot, template, CAT["angles"], other)
            assert len(cols) == 2
            (svg_a, head_a, _), (svg_b, head_b, note_b) = cols
            ET.fromstring(svg_a), ET.fromstring(svg_b)
            assert svg_a != svg_b
            assert i18n.t("ko", "suggested") in head_a and i18n.t("ko", "other") in head_b
            assert note_b == cards.esc(shot["compare"][other])
            (_, head_en, _), (_, _, note_en) = cards.compare_columns(i, DEMO_EN["shots"][i - 1], template,
                                                                    CAT["angles"], other, "en")
            assert "Suggested" in head_en and note_en == cards.esc(DEMO_EN["shots"][i - 1]["compare"][other])
            page = cards.compare_sketch_html(i, shot, template, CAT["angles"], other)
            assert page.count("<svg") == 2 and "rough" in page
            plain = cards.compare_plain_html(i, shot, template, CAT["angles"], other)
            assert plain.count("data:image/svg+xml;base64,") == 2 and "<script" not in plain


def test_compare_falls_back_to_the_angle_catalog_without_scene_text():
    shot = copy.deepcopy(DEMO["shots"][1])
    shot.pop("compare")
    template = CAT["templates"][shot["template_id"]]
    (_, _, _), (_, _, note) = cards.compare_columns(2, shot, template, CAT["angles"], "low")
    assert note == cards.esc(CAT["angles"]["low"]["effect"]["ko"])


def test_compare_page_works_without_rough():
    shot = DEMO["shots"][0]
    cols = cards.compare_columns(1, shot, CAT["templates"][shot["template_id"]], CAT["angles"], "high")
    page = sketch.compare_html(cols, use_rough=False)
    assert "<script" not in page and page.count("<svg") == 2


def test_app_has_the_compare_toggle():
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert 't(lang, "compare_label")' in source and "st.toggle(" in source and "compare_plain_html" in source
    assert "Compare angles" in i18n.t("ko", "compare_label") and i18n.t("en", "compare_label") == "Compare angles"


# ------------------------------------------------------------ languages

def _strings(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)
    elif isinstance(value, str):
        yield value


HANGUL = re.compile(r"[\uac00-\ud7a3]")


def test_every_interface_text_has_korean_and_english():
    for table in (i18n.TEXT, i18n.LOCATIONS, i18n.GAZE, i18n.ACTIONS):
        for key, pair in table.items():
            assert set(pair) == {"ko", "en"}, key
            assert pair["ko"].strip() and pair["en"].strip(), key
            assert not HANGUL.search(pair["en"]) or key in ("lang_label", "compare_label"), key
    assert set(i18n.GAZE) == set(scene.GAZE_TARGETS) and set(i18n.ACTIONS) == set(scene.ACTIONS)


def test_catalogs_and_demo_have_both_languages_everywhere():
    for entry in list(CAT["templates"].values()) + list(CAT["angles"].values()):
        for field in ("name", "term", "effect"):
            assert set(entry[field]) == {"ko", "en"}, (entry["id"], field)
    for field in ("camera",):
        for angle in CAT["angles"].values():
            assert set(angle[field]) == {"ko", "en"}
    assert not any(HANGUL.search(x) for x in _strings(DEMO_EN)), "Korean text left in the English demo"
    assert not any(HANGUL.search(x) for x in _strings(SAMPLE_EN))
    assert any(HANGUL.search(x) for x in _strings(DEMO))


def test_english_demo_is_valid_and_matches_the_english_sample():
    lines, errors = scene.parse_dialogue(SAMPLE_EN["dialogue"], 2, "en")
    assert errors == [] and [l.raw for l in lines] == ["A: Do you want to come too?", "B: I'm fine. Go ahead."]
    assert scene.validate_model_output(DEMO_EN, lines, ["A", "B"], CAT["templates"], CAT["angles"], "en") == []
    out = pipeline.make_output(2, SAMPLE_EN["dialogue"], "indoor", SAMPLE_EN["intention"], False, CAT, lang="en")
    assert out["kind"] == "result" and out["lines"][0].raw == "A: Do you want to come too?"
    edited = pipeline.make_output(2, SAMPLE_EN["dialogue"] + "\nA: Wait.", "indoor", SAMPLE_EN["intention"], False, CAT, lang="en")
    assert edited["kind"] == "demo_custom"


def test_sample_language_is_detected_for_the_language_switch():
    for lang in ("ko", "en"):
        s = pipeline.sample(CAT, lang)
        snap = scene.snapshot(s["cast_count"], s["dialogue"], s["location"], s["intention"])
        assert pipeline.sample_language(snap, CAT) == lang
    assert pipeline.sample_language(scene.snapshot(2, "A: hi", "indoor", ""), CAT) is None


def test_errors_follow_the_language():
    _, errors = scene.parse_dialogue("A: Hi\nC: Me too", 2, "en")
    assert errors == ["Line 2 “C: Me too”: speaker C is not in this scene. A 2-person scene can use only A and B."]
    _, errors = scene.parse_dialogue("", 1, "en")
    assert errors == ["Please write at least one line, in the form “A: line”."]
    _, errors = scene.parse_dialogue("Hello", 1, "en")
    assert "Line 1" in errors[0] and "no speaker" in errors[0]
    assert pipeline.make_output(2, "", "indoor", "", False, CAT, lang="en")["errors"][0].startswith("Please write")
    out = pipeline.make_output(2, SAMPLE["dialogue"], "indoor", SAMPLE["intention"], True, CAT,
                               load_config=lambda: None, lang="en")
    assert out["kind"] == "live_error" and out["message"] == pipeline.NOT_CONFIGURED_EN
    data = copy.deepcopy(DEMO_EN)
    data["shots"].pop()
    problems = scene.validate_model_output(data, sample_lines(), ["A", "B"], CAT["templates"], CAT["angles"], "en")
    assert any("exactly 3 shots" in p for p in problems) and not any(HANGUL.search(p) for p in problems)


def test_english_cards_have_no_korean_except_the_users_lines():
    lines, _ = scene.parse_dialogue(SAMPLE_EN["dialogue"], 2, "en")
    for i, shot in enumerate(DEMO_EN["shots"], start=1):
        template, angle = CAT["templates"][shot["template_id"]], CAT["angles"][shot["angle_id"]]
        card = cards.shot_card(i, shot, template, angle, scene.dialogue_for_shot(shot, lines), "en")
        svgs = [base64.b64decode(m).decode("utf-8") for m in re.findall(r"base64,([A-Za-z0-9+/=]+)", card)]
        text = re.sub(r"base64,[A-Za-z0-9+/=]+", "", card) + "".join(svgs)
        assert not HANGUL.search(text), HANGUL.findall(text)[:5]
        assert "Why this shot" in card and "How close (shot size)" in card
    assert not HANGUL.search(cards.suggestions_html(DEMO_EN["suggestions"], "en"))
    assert not HANGUL.search(cards.angle_guide_html(CAT["angles"], CAT["angle_order"], "en"))
    assert not HANGUL.search(sketch.compare_html(cards.compare_columns(
        2, DEMO_EN["shots"][1], CAT["templates"]["ots_close_up"], CAT["angles"], "low", "en"), use_rough=False, lang="en"))


def test_plain_words_come_first_and_the_film_term_is_kept():
    assert i18n.name_with_term(CAT["angles"]["high"], "ko") == "위에서 내려다보기 (하이 앵글)"
    assert i18n.name_with_term(CAT["angles"]["eye_level"], "en") == "At eye height (eye level)"
    assert i18n.name_with_term(CAT["templates"]["ots_close_up"], "ko") == "어깨 너머로 얼굴 가까이 (오버 더 숄더 클로즈업)"


def test_app_has_a_language_switch_that_updates_the_sample():
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert 'key="lang"' in source and "on_change=on_language_change" in source
    assert "pipeline.sample_language(" in source and "i18n.localize(out[\"data\"], lang)" in source
    assert not HANGUL.search(re.sub(r'"""[\s\S]*?"""|#.*', "", source)), "Korean text should live in i18n.py"


# ------------------------------------------------------------ eye level

def _eye_line_y(svg):
    root = ET.fromstring(svg)
    for el in root.iter():
        if el.tag.endswith("line") and el.get("stroke") == storyboard.EYE_LINE:
            return float(el.get("y1"))
    return None


def test_eye_level_panels_draw_an_eye_line_and_other_angles_do_not():
    roles = {"medium_two_shot": {"B": "left", "A": "right"}, "single_medium": {"A": "figure"},
             "ots_close_up": {"B": "subject", "A": "foreground"}, "wide_empty_space": {"B": "figure", "A": "absent"}}
    for template_id, r in roles.items():
        for angle in ("low", "high"):
            assert _eye_line_y(storyboard.render_panel(template_id, angle, r)) is None, (template_id, angle)
        svg = storyboard.render_panel(template_id, "eye_level", r)
        assert _eye_line_y(svg) is not None and "눈높이" in svg, template_id
        assert "eye level" in storyboard.render_panel(template_id, "eye_level", r, lang="en")


def test_eye_line_passes_through_the_eyes():
    # Medium shot: the line sits at the head centres, which are at the same height for A and B.
    h, base = storyboard._MED["eye_level"]
    head = storyboard._Fig(98.0, base, h, "eye_level")
    svg = storyboard.render_panel("medium_two_shot", "eye_level", {"B": "left", "A": "right"})
    assert abs(_eye_line_y(svg) - head.cy) < 0.5
    # Wide shot: camera height = horizon, so a standing person's eyes are on it.
    spec = storyboard._WIDE["eye_level"]
    fig = storyboard._Fig(120.0, spec["base"], spec["h"], "eye_level")
    assert abs(fig.cy - spec["hy"]) < 4
    # Over the shoulder: both heads at the same height.
    g = storyboard._OTS["eye_level"]
    assert g["head"][1] == g["fg"][1] + 4 or abs(g["head"][1] - g["fg"][1]) <= 4


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print("ok  ", name)
        except Exception as error:  # noqa: BLE001
            failed += 1
            print("FAIL", name, "->", repr(error))
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
