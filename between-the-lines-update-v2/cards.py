"""HTML builders for the storyboard cards. Plain Python, no Streamlit.

Every piece of text that comes from the user or from a model is escaped here.
SVG panels are embedded as <img> data URIs, which render reliably inside Streamlit.
Every function takes `lang` ("ko" or "en"); interface words come from i18n.py and catalog
texts from the {"ko", "en"} pairs in the data files.
"""
from __future__ import annotations

import base64
import html

import i18n
import storyboard
from i18n import pick, t

CSS = (
    "<style>"
    ".btl-badge{display:inline-block;border:1.5px solid #27508A;color:#27508A;border-radius:4px;padding:2px 10px;font-weight:600;font-size:.9rem}"
    ".btl-badge.live{background:#27508A;color:#fff}"
    ".btl-card{background:#fff;border:1px solid #CBD2DA;border-radius:4px;padding:16px;margin:0 0 16px}"
    ".btl-head{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap;margin:0 0 12px}"
    ".btl-num{display:inline-block;min-width:1.7em;text-align:center;border:1.5px solid #27508A;color:#27508A;border-radius:4px;font-weight:700}"
    ".btl-title{font-size:1.1rem;font-weight:700}"
    ".btl-chip{font-size:.82rem;border-radius:4px;padding:1px 8px;background:#E9ECF0;color:#18212C}"
    ".btl-term{font-size:.82rem;color:#46515F}"
    ".btl-body{display:flex;flex-wrap:wrap;gap:18px}"
    ".btl-visual{flex:1 1 300px;min-width:0}"
    ".btl-visual img{display:block;width:100%;height:auto;border:2px solid #18212C}"
    ".btl-angle{display:flex;gap:10px;align-items:center;margin-top:10px;font-size:.85rem;color:#46515F;line-height:1.4}"
    ".btl-angle img{width:112px;flex:none;border:1px solid #CBD2DA;background:#F3F4F6}"
    ".btl-rows-wrap{flex:1 1 300px;min-width:0}"
    ".btl-rows{margin:0}"
    ".btl-rows dt{font-weight:700;font-size:.82rem;color:#46515F;margin-top:10px}"
    ".btl-rows dt:first-child{margin-top:0}"
    ".btl-rows dd{margin:2px 0 0}"
    ".btl-sub{color:#46515F;font-size:.9rem}"
    ".btl-say{border-left:3px solid #27508A;padding-left:10px}"
    ".btl-silent{color:#46515F;font-style:italic}"
    ".btl-reason{background:#FBF3F1;border-left:3px solid #C0392B;padding:6px 10px}"
    ".btl-sugg{display:flex;flex-wrap:wrap;gap:14px;margin:0 0 12px}"
    ".btl-sugg>div{flex:1 1 260px;background:#fff;border:1px solid #CBD2DA;border-top:3px solid #C0392B;border-radius:4px;padding:12px 14px}"
    ".btl-sugg h4{margin:0 0 2px;font-size:1rem}"
    ".btl-compare{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}"
    ".btl-compare>div{background:#fff;border:1px solid #CBD2DA;border-radius:4px;padding:10px}"
    ".btl-compare img{display:block;width:100%;height:auto;border:2px solid #18212C;margin-bottom:8px}"
    ".btl-compare p{margin:0 0 6px;font-size:.9rem}"
    "</style>"
)


def esc(value) -> str:
    return html.escape(str(value), quote=True).replace("\n", "<br>")


def svg_img(svg: str, alt: str) -> str:
    data = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f'<img alt="{html.escape(alt, quote=True)}" src="data:image/svg+xml;base64,{data}">'


def mode_badge(live: bool, lang: str = "ko") -> str:
    if live:
        return f'<span class="btl-badge live">{esc(t(lang, "mode_live"))}</span>'
    return f'<span class="btl-badge">{esc(t(lang, "mode_demo"))}</span>'


def result_badge(mode: str, model: str | None = None, lang: str = "ko") -> str:
    if mode == "demo":
        return f'<span class="btl-badge">{esc(t(lang, "result_demo"))}</span>'
    return f'<span class="btl-badge live">{esc(t(lang, "result_live", model=model or t(lang, "model")))}</span>'


def _alt(index: int, template: dict, angle: dict, lang: str) -> str:
    return f'{t(lang, "shot", n=index)}: {pick(template["name"], lang)}, {pick(angle["name"], lang)}'


def shot_header_html(index: int, template: dict, angle: dict, lang: str = "ko") -> str:
    return (
        f'<div class="btl-head"><span class="btl-num">{index}</span>'
        f'<span class="btl-title">{esc(pick(template["name"], lang))}</span>'
        f'<span class="btl-chip">{esc(pick(angle["name"], lang))}</span></div>'
    )


def _hints_text(shot: dict, lang: str) -> str:
    """One line per character: the pose and the gaze that the drawing shows."""
    gaze, actions = shot.get("gaze") or {}, shot.get("actions") or {}
    rows = []
    for char in sorted(set(gaze) | set(actions)):
        if shot["roles"].get(char) == "absent":
            continue
        bits = []
        if char in actions:
            bits.append(pick(i18n.ACTIONS.get(actions[char], str(actions[char])), lang))
        if char in gaze:
            bits.append(pick(i18n.GAZE.get(gaze[char], str(gaze[char])), lang))
        rows.append(f"<b>{esc(char)}</b> {esc(' · '.join(bits))}")
    return "<br>".join(rows)


def shot_details_html(shot: dict, template: dict, angle: dict, dialogue_lines, lang: str = "ko") -> str:
    """The text column of a card. `shot` must already be in one language (see i18n.localize)."""
    focus = shot.get("angle_focus")
    focus_text = esc(t(lang, "focus", who=focus)) if focus else ""
    if dialogue_lines:
        said = "<br>".join(esc(line.raw) for line in dialogue_lines)
        dialogue = f'<dd class="btl-say">{said}</dd>'
    else:
        dialogue = f'<dd class="btl-silent">{esc(t(lang, "no_dialogue"))}</dd>'
    hints = _hints_text(shot, lang)
    hints_row = f'<dt>{esc(t(lang, "f_hints"))}</dt><dd>{hints}</dd>' if hints else ""
    return (
        '<dl class="btl-rows">'
        f'<dt>{esc(t(lang, "f_reason"))}</dt><dd class="btl-reason">{esc(shot["reason"])}</dd>'
        f'<dt>{esc(t(lang, "f_size"))}</dt><dd><b>{esc(i18n.name_with_term(template, lang))}</b><br>'
        f'<span class="btl-sub">{esc(pick(template["effect"], lang))}</span></dd>'
        f'<dt>{esc(t(lang, "f_angle"))}</dt><dd><b>{esc(i18n.name_with_term(angle, lang))}</b>{focus_text}<br>'
        f'<span class="btl-sub">{esc(pick(angle["effect"], lang))}</span></dd>'
        f'<dt>{esc(t(lang, "f_camera"))}</dt><dd>{esc(shot["camera_position"])}</dd>'
        f'<dt>{esc(t(lang, "f_place"))}</dt><dd>{esc(shot["placement_and_action"])}</dd>'
        f'{hints_row}'
        f'<dt>{esc(t(lang, "f_dialogue"))}</dt>{dialogue}'
        f'<dt>{esc(t(lang, "f_acting"))}</dt><dd>{esc(shot["acting_note"])}</dd>'
        "</dl>"
    )


def panel_svgs(index: int, shot: dict, template: dict, angle: dict, lang: str = "ko") -> tuple[str, str, str]:
    """(panel, camera height diagram, plan view) for one shot, as plain SVG strings."""
    kwargs = dict(props=shot.get("props", ()))
    panel = storyboard.render_panel(
        shot["template_id"], shot["angle_id"], shot["roles"], alt=_alt(index, template, angle, lang),
        gaze=shot.get("gaze"), actions=shot.get("actions"), lang=lang, **kwargs,
    )
    side = storyboard.angle_diagram(shot["angle_id"])
    top = storyboard.blocking_diagram(shot["template_id"], shot["angle_id"], shot["roles"], gaze=shot.get("gaze"),
                                      lang=lang, **kwargs)
    return panel, side, top


def shot_sketch_html(index: int, shot: dict, template: dict, angle: dict, lang: str = "ko") -> str:
    """The hand-drawn panel page for st.components.v1.html (panel plus the two small diagrams)."""
    import sketch  # only needed for the hand-drawn page; the plain-image card works without it

    panel, side, top = panel_svgs(index, shot, template, angle, lang)
    return sketch.sketch_html(panel, side, top, esc(t(lang, "side_caption")), esc(t(lang, "top_caption")), lang=lang)


def shot_card(index: int, shot: dict, template: dict, angle: dict, dialogue_lines, lang: str = "ko") -> str:
    """The whole card as one HTML string, with plain (not hand-drawn) images.

    The app uses this when the Rough.js component cannot be shown."""
    panel, side, top = panel_svgs(index, shot, template, angle, lang)
    return (
        '<div class="btl-card">'
        f"{shot_header_html(index, template, angle, lang)}"
        '<div class="btl-body">'
        f'<div class="btl-visual">{svg_img(panel, _alt(index, template, angle, lang))}'
        f'<div class="btl-angle">{svg_img(side, t(lang, "side_img"))}'
        f'<span><b>{esc(pick(angle["name"], lang))}</b> · {esc(pick(angle["camera"], lang))}</span></div>'
        f'<div class="btl-angle">{svg_img(top, t(lang, "top_img"))}<span>{esc(t(lang, "top_caption"))}</span></div></div>'
        f'<div class="btl-rows-wrap">{shot_details_html(shot, template, angle, dialogue_lines, lang)}</div>'
        "</div></div>"
    )


def suggestions_html(suggestions: dict, lang: str = "ko") -> str:
    kinds = {"action": t(lang, "sugg_action"), "dialogue": t(lang, "sugg_dialogue")}
    parts = []
    for slot, title in (("before", t(lang, "sugg_before")), ("after", t(lang, "sugg_after"))):
        item = suggestions[slot]
        parts.append(
            f'<div><h4>{esc(title)}</h4><p class="btl-sub" style="margin:0 0 8px">{esc(kinds[item["kind"]])}</p>'
            f'<p style="margin:0 0 8px">{esc(item["text"])}</p>'
            f'<p class="btl-sub" style="margin:0"><b>{esc(t(lang, "sugg_effect"))}</b> {esc(item["effect"])}</p></div>'
        )
    return f'<div class="btl-sugg">{"".join(parts)}</div>'


def assumptions_html(assumptions: list[str], lang: str = "ko") -> str:
    if not assumptions:
        return ""
    items = " ".join(esc(a) for a in assumptions)
    return f'<p class="btl-sub"><b>{esc(t(lang, "assumptions"))}</b> {items}</p>'


def angle_guide_html(angles: dict, order: list[str], lang: str = "ko") -> str:
    cells = []
    for angle_id in order:
        angle = angles[angle_id]
        cells.append(
            "<div>"
            f'{svg_img(storyboard.angle_diagram(angle_id), pick(angle["name"], lang))}'
            f'<p><b>{esc(pick(angle["name"], lang))}</b> <span class="btl-term">({esc(pick(angle["term"], lang))})</span></p>'
            f'<p class="btl-sub">{esc(pick(angle["camera"], lang))}</p>'
            f'<p class="btl-sub">{esc(pick(angle["effect"], lang))}</p>'
            "</div>"
        )
    return f'<div class="btl-compare">{"".join(cells)}</div>'


# ------------------------------------------------------------ Compare angles

def other_angles(shot: dict, order: list[str]) -> list[str]:
    """The angles this shot does not use, in catalog order."""
    return [a for a in order if a != shot["angle_id"]]


def compare_columns(index: int, shot: dict, template: dict, angles: dict, other_id: str, lang: str = "ko"):
    """Two (panel_svg, head_html, note_html) tuples: the suggested angle, then the chosen other angle.

    The note under the other angle comes from the shot's own "compare" text when there is one
    (it is written for this scene and intention), and from the angle catalog otherwise."""
    chosen, other = angles[shot["angle_id"]], angles[other_id]
    focus = shot.get("angle_focus")
    focus_text = esc(t(lang, "focus", who=focus)) if focus else ""

    def panel(angle_id: str, angle: dict) -> str:
        return storyboard.render_panel(
            shot["template_id"], angle_id, shot["roles"], alt=_alt(index, template, angle, lang),
            gaze=shot.get("gaze"), actions=shot.get("actions"), props=shot.get("props", ()), lang=lang,
        )

    note = (shot.get("compare") or {}).get(other_id)
    other_note = pick(note, lang) if note else pick(other["effect"], lang)
    return [
        (panel(shot["angle_id"], chosen),
         f'<span class="tag pick">{esc(t(lang, "suggested"))}</span><b>{esc(i18n.name_with_term(chosen, lang))}</b>{focus_text}',
         esc(pick(chosen["effect"], lang))),
        (panel(other_id, other),
         f'<span class="tag">{esc(t(lang, "other"))}</span><b>{esc(i18n.name_with_term(other, lang))}</b>',
         esc(other_note)),
    ]


def compare_sketch_html(index: int, shot: dict, template: dict, angles: dict, other_id: str, lang: str = "ko") -> str:
    import sketch  # only needed for the hand-drawn page

    return sketch.compare_html(compare_columns(index, shot, template, angles, other_id, lang), lang=lang)


def compare_plain_html(index: int, shot: dict, template: dict, angles: dict, other_id: str, lang: str = "ko") -> str:
    """Same comparison with plain (not hand-drawn) images, used when Rough.js cannot be shown."""
    cells = []
    for svg, head, note in compare_columns(index, shot, template, angles, other_id, lang):
        head = head.replace('class="tag pick"', 'class="btl-chip" style="background:#FBE9E7;color:#A12A1E"')
        head = head.replace('class="tag"', 'class="btl-chip"')
        cells.append(f'<div><p>{head}</p>{svg_img(svg, t(lang, "compare_img"))}<p class="btl-sub">{note}</p></div>')
    return f'<div class="btl-compare">{"".join(cells)}</div>'
