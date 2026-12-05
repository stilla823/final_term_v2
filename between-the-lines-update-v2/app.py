"""Between the Lines: turn a short dialogue scene into a three-shot storyboard.

Run with:  streamlit run app.py

This file only draws the page. The logic lives in pipeline.py, scene.py,
storyboard.py, sketch.py, cards.py and model_adapter.py. Every text on the page
comes from i18n.py or from the {"ko", "en"} pairs in the data files.
"""
from pathlib import Path

import streamlit as st

import cards
import i18n
import pipeline
import scene
from i18n import t

# The hand-drawn (Rough.js) panels are an extra. If anything about them fails, the app still
# works and shows the same cards with plain images, and says why under the storyboard.
SKETCH_PROBLEM = None
try:
    import sketch
    import streamlit.components.v1 as components

    if sketch.rough_source() is None:
        SKETCH_PROBLEM = "rough_bundle"
except Exception as error:  # noqa: BLE001
    sketch = components = None
    SKETCH_PROBLEM = f"{type(error).__name__}: {error}"

# Globe icon + "Language", the same in both languages. Kept here too, so this file also works
# with an older i18n.py that does not define it.
LANGUAGE_BUTTON = getattr(i18n, "LANGUAGE_BUTTON", ":material/language: Language")

st.set_page_config(page_title="Between the Lines", page_icon="🎬", layout="wide")
st.markdown(cards.CSS, unsafe_allow_html=True)


@st.cache_data
def get_catalogs():
    return pipeline.load_catalogs(Path(__file__).parent / "data")


CAT = get_catalogs()

# The scene the user submitted lives under these plain keys. They are never widget keys.
# Each language has its own set of input widgets (keys like "w_cast_n_en"), copied from and to
# these values. Switching the language therefore never asks a widget to read a choice that was
# stored under the other language's labels ("2명" vs "2"), which is what crashed the app.
FIELDS = ("live", "cast_n", "dialogue", "location", "intention")
DEFAULTS = {"live": False, "cast_n": 2, "dialogue": "", "location": "indoor", "intention": ""}

for key, value in {"lang": i18n.DEFAULT, "output": None, **DEFAULTS}.items():
    st.session_state.setdefault(key, value)


def L() -> str:
    return i18n.norm(st.session_state.get("lang"))


def wkey(name: str, lang: str = "") -> str:
    return f"w_{name}_{lang or L()}"


def clean(name: str, value):
    """Turn any stored value into a valid one, so a strange widget value can never crash the page."""
    if name == "cast_n":
        if value in (1, 2):
            return value
        digits = "".join(ch for ch in str(value) if ch.isdigit())
        return int(digits) if digits in ("1", "2") else DEFAULTS["cast_n"]
    if name == "location":
        return value if value in scene.LOCATIONS else DEFAULTS["location"]
    if name == "live":
        return bool(value)
    return value if isinstance(value, str) else DEFAULTS[name]


for name in FIELDS:
    st.session_state[name] = clean(name, st.session_state[name])


def reset_widgets():
    """Forget the input widgets of both languages; they are filled again from the saved values."""
    for name in FIELDS:
        for lang in i18n.LANGS:
            st.session_state.pop(wkey(name, lang), None)


def seed_widgets():
    """Before the form is drawn: give the widgets of the current language the saved values."""
    for name in FIELDS:
        if wkey(name) not in st.session_state:
            st.session_state[wkey(name)] = st.session_state[name]


def commit_form():
    """The form was submitted: keep what the user entered as the saved values."""
    for name in FIELDS:
        st.session_state[name] = clean(name, st.session_state.get(wkey(name), st.session_state[name]))


def load_sample(to_demo: bool = False):
    sample = pipeline.sample(CAT, L())
    st.session_state.update(
        cast_n=sample["cast_count"], dialogue=sample["dialogue"],
        location=sample["location"], intention=sample["intention"], output=None,
    )
    if to_demo:
        st.session_state["live"] = False
    reset_widgets()


def request_retry():
    st.session_state["_retry"] = True


def on_language_change():
    """Swap the sample text into the new language, and redo the check so messages follow the language.

    Only the saved values are read here, never the widgets of the old language."""
    form = scene.snapshot(st.session_state["cast_n"], st.session_state["dialogue"],
                          st.session_state["location"], st.session_state["intention"])
    if pipeline.sample_language(form, CAT) not in (None, L()):
        sample = pipeline.sample(CAT, L())
        st.session_state.update(dialogue=sample["dialogue"], intention=sample["intention"])
    reset_widgets()
    if st.session_state["output"] is not None and not st.session_state["live"]:
        st.session_state["_retry"] = True


def sketch_problem_text() -> str:
    return t(L(), "sketch_missing") if SKETCH_PROBLEM == "rough_bundle" else str(SKETCH_PROBLEM)


def show_shot(index: int, shot: dict, lines) -> None:
    """One shot card. The panel is a Rough.js hand-drawn sketch inside an HTML component.

    If the component cannot be used (Rough.js file missing or changed, or no components API),
    the same card is shown with plain images instead, so the app still works."""
    global SKETCH_PROBLEM
    lang = L()
    template, angle = CAT["templates"][shot["template_id"]], CAT["angles"][shot["angle_id"]]
    dialogue = scene.dialogue_for_shot(shot, lines)
    page = None
    if SKETCH_PROBLEM is None:
        try:
            page = cards.shot_sketch_html(index, shot, template, angle, lang)
        except Exception as error:  # noqa: BLE001
            SKETCH_PROBLEM = f"{type(error).__name__}: {error}"
    if page is None:
        st.markdown(cards.shot_card(index, shot, template, angle, dialogue, lang), unsafe_allow_html=True)
        show_compare(index, shot, template)
        return
    try:
        box = st.container(border=True)
    except TypeError:  # Streamlit older than 1.29 has no bordered containers
        box = st.container()
    with box:
        st.markdown(cards.shot_header_html(index, template, angle, lang), unsafe_allow_html=True)
        visual, details = st.columns([5, 6], gap="medium")
        with details:
            st.markdown(cards.shot_details_html(shot, template, angle, dialogue, lang), unsafe_allow_html=True)
        with visual:
            try:
                components.html(page, height=sketch.FALLBACK_HEIGHT)
            except Exception:  # keep the page alive; show the panel as a plain image
                panel, _, _ = cards.panel_svgs(index, shot, template, angle, lang)
                st.markdown(cards.svg_img(panel, t(lang, "shot", n=index)), unsafe_allow_html=True)
        show_compare(index, shot, template)


def show_compare(index: int, shot: dict, template: dict) -> None:
    """Compare angles: the same shot redrawn with another angle, next to the suggested one.

    Nothing is generated. The other angle is drawn by the same code as the main panel."""
    global SKETCH_PROBLEM
    lang = L()
    if not st.toggle(t(lang, "compare_label"), key=f"compare_on_{index}", help=t(lang, "compare_help")):
        return
    others = cards.other_angles(shot, CAT["angle_order"])
    other_id = st.radio(
        t(lang, "compare_pick"), others, key=f"compare_angle_{index}_{lang}", horizontal=True,
        format_func=lambda a: i18n.name_with_term(CAT["angles"][a], lang),
    )
    if other_id not in others:  # never trust a stored choice blindly
        other_id = others[0]
    page = None
    if SKETCH_PROBLEM is None:
        try:
            page = cards.compare_sketch_html(index, shot, template, CAT["angles"], other_id, lang)
        except Exception as error:  # noqa: BLE001
            SKETCH_PROBLEM = f"{type(error).__name__}: {error}"
    shown = False
    if page is not None:
        try:
            components.html(page, height=sketch.COMPARE_FALLBACK_HEIGHT)
            shown = True
        except Exception:  # noqa: BLE001  fall back to plain images below
            pass
    if not shown:
        st.markdown(cards.compare_plain_html(index, shot, template, CAT["angles"], other_id, lang), unsafe_allow_html=True)
    st.caption(t(lang, "compare_note"))


def live_help():
    with st.expander(t(L(), "live_help_title")):
        st.markdown(pipeline.message("live_help", L()))


# ------------------------------------------------------------ header and language
def language_menu():
    """A small "🌐 Language" button at the top right that opens the language choice.

    The labels never change with the language (한국어 is always 한국어), so this widget is safe."""
    kwargs = dict(key="lang", format_func=i18n.LANG_LABELS.get, on_change=on_language_change)
    if hasattr(st, "popover"):
        with st.popover(LANGUAGE_BUTTON):
            st.radio(LANGUAGE_BUTTON, list(i18n.LANGS), label_visibility="collapsed", **kwargs)
    else:  # Streamlit older than 1.32: a plain switch with the same label
        st.radio(LANGUAGE_BUTTON, list(i18n.LANGS), horizontal=True, **kwargs)


_, lang_box = st.columns([5, 1])
with lang_box:
    language_menu()
lang = L()
st.title("Between the Lines")
st.caption(t(lang, "app_caption"))

left, right = st.columns([4, 8], gap="large")

# ------------------------------------------------------------ scene input
with left:
    st.subheader(t(lang, "input_title"))
    st.button(t(lang, "load_sample"), key="load_sample_btn", on_click=load_sample)
    badge_slot = st.empty()

    # Everything the user types sits in one form. Nothing is sent to the server, and the page
    # does not rerun, until the user presses the submit button. Moving from one field to the
    # next therefore cannot reset what was typed.
    seed_widgets()
    with st.form(f"scene_form_{lang}", clear_on_submit=False):
        st.toggle(t(lang, "live_toggle"), key=wkey("live"), help=t(lang, "live_toggle_help"))
        st.radio(t(lang, "cast"), [1, 2], key=wkey("cast_n"), horizontal=True,
                 format_func=lambda n: t(lang, "cast_n", n=n))
        st.text_area(
            t(lang, "dialogue"), key=wkey("dialogue"), height=170,
            placeholder=t(lang, "dialogue_placeholder"), help=t(lang, "dialogue_help"),
        )
        st.caption(t(lang, "dialogue_caption"))
        st.selectbox(
            t(lang, "location"), list(scene.LOCATIONS), key=wkey("location"),
            format_func=lambda k: i18n.pick(i18n.LOCATIONS[k], lang), help=t(lang, "location_help"),
        )
        st.text_input(
            t(lang, "intention"), key=wkey("intention"), help=t(lang, "intention_help"),
            placeholder=t(lang, "intention_placeholder"),
        )
        generate_clicked = st.form_submit_button(t(lang, "make"), type="primary", on_click=commit_form)

    messages = st.container()

    with st.expander(t(lang, "angle_guide")):
        st.markdown(cards.angle_guide_html(CAT["angles"], CAT["angle_order"], lang), unsafe_allow_html=True)
        st.caption(i18n.pick(CAT["disclaimer"], lang))

snapshot = scene.snapshot(
    st.session_state["cast_n"], st.session_state["dialogue"],
    st.session_state["location"], st.session_state["intention"],
)

retry_requested = st.session_state.pop("_retry", False)
if generate_clicked or retry_requested:
    with st.spinner(t(lang, "spinner_live") if st.session_state["live"] else t(lang, "spinner_demo")):
        st.session_state["output"] = pipeline.make_output(
            st.session_state["cast_n"], st.session_state["dialogue"],
            st.session_state["location"], st.session_state["intention"],
            st.session_state["live"], CAT, lang=lang,
        )

# The label shows the mode the app is actually in (the last one that was submitted).
badge_slot.markdown(cards.mode_badge(st.session_state["live"], lang), unsafe_allow_html=True)

out = st.session_state["output"]
fresh = out is not None and out["snapshot"] == snapshot

with messages:
    if fresh and out["kind"] == "invalid":
        for message in out["errors"]:
            st.error(message)

# ------------------------------------------------------------ storyboard
with right:
    st.subheader(t(lang, "board_title"))

    if out is None:
        st.caption(t(lang, "empty_board"))
    elif not fresh:
        st.info(t(lang, "input_changed"))
    elif out["kind"] == "invalid":
        st.info(t(lang, "fix_left"))
    elif out["kind"] == "demo_custom":
        st.warning(t(lang, "demo_custom"))
        st.button(t(lang, "reload_sample"), key="reload_btn", on_click=load_sample)
        live_help()
    elif out["kind"] in ("live_error", "live_invalid"):
        st.error(out["message"])
        if out["kind"] == "live_invalid":
            with st.expander(t(lang, "details")):
                for problem in out["problems"]:
                    st.write("- " + problem)
        c1, c2 = st.columns(2)
        c1.button(t(lang, "retry"), key="retry_btn", on_click=request_retry)
        c2.button(t(lang, "load_sample"), key="demo_btn", on_click=load_sample, kwargs={"to_demo": True})
        live_help()
    else:
        data, lines = i18n.localize(out["data"], lang), out["lines"]
        st.markdown(cards.result_badge(out["mode"], out["model"], lang), unsafe_allow_html=True)
        for i, shot in enumerate(data["shots"], start=1):
            show_shot(i, shot, lines)
        if SKETCH_PROBLEM:
            st.caption(t(lang, "sketch_problem", reason=sketch_problem_text()))
        st.markdown(cards.assumptions_html(data.get("assumptions", []), lang), unsafe_allow_html=True)

        st.subheader(t(lang, "suggest_title"))
        st.caption(t(lang, "suggest_caption"))
        st.markdown(cards.suggestions_html(data["suggestions"], lang), unsafe_allow_html=True)

st.divider()
st.caption(t(lang, "footer") + (t(lang, "footer_rough") if SKETCH_PROBLEM is None else ""))
