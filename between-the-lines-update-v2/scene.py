"""Scene parsing and validation for Between the Lines.

Everything here is plain Python (no Streamlit), so it can be tested on its own.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import i18n

SPEAKERS = ("A", "B")
LOCATIONS = {k: v["ko"] for k, v in i18n.LOCATIONS.items()}   # id (sent to the model) -> Korean label
LINE_RE = re.compile(r"^\s*([A-Za-z])\s*[:：]\s*(.*?)\s*$")
SHOT_COUNT = 3
SHOT_TEXT_FIELDS = ("camera_position", "placement_and_action", "acting_note", "reason")

# What the storyboard drawing can show. "gaze" and "actions" map a character ID to one of these IDs.
# The labels are what the shot card prints, so the words match the arrows and poses in the panel.
# Both languages live in i18n.py; these Korean-label dicts are kept for older code and tests.
GAZE_TARGETS = {k: v["ko"] for k, v in i18n.GAZE.items()}
ACTIONS = {k: v["ko"] for k, v in i18n.ACTIONS.items()}
PROPS = ("door",)


@dataclass(frozen=True)
class Line:
    id: str       # "L1", "L2", ...
    speaker: str  # "A" or "B"
    text: str     # the words after the speaker label
    raw: str      # the line exactly as typed (outer whitespace removed)
    number: int   # 1-based line number in the text field


def cast_for(cast_count: int) -> list[str]:
    return list(SPEAKERS[:cast_count])


def _m(lang: str, ko: str, en: str) -> str:
    """Pick the message for the interface language."""
    return en if lang == "en" else ko


def _cast_phrase(cast: list[str], lang: str = "ko") -> str:
    if lang == "en":
        return "only A" if len(cast) == 1 else "only A and B"
    return "A만" if len(cast) == 1 else "A와 B만"


def _short(raw: str, limit: int = 24) -> str:
    raw = raw.strip()
    return raw if len(raw) <= limit else raw[:limit] + "…"


EMPTY_DIALOGUE = {
    "ko": "대사를 입력해 주세요. 한 줄에 한 마디씩 “A: 대사”처럼 적어요.",
    "en": "Please write at least one line, in the form “A: line”.",
}


def parse_dialogue(dialogue: str, cast_count: int, lang: str = "ko") -> tuple[list[Line], list[str]]:
    """Return (lines, errors). Errors name the line, in the interface language (ko or en)."""
    lang = i18n.norm(lang)
    cast = cast_for(cast_count)
    if not dialogue.strip():
        return [], [EMPTY_DIALOGUE[lang]]

    lines: list[Line] = []
    errors: list[str] = []
    for number, raw in enumerate(dialogue.splitlines(), start=1):
        if not raw.strip():
            continue
        match = LINE_RE.match(raw)
        if not match:
            if lang == "en":
                example = "“A: line”" if len(cast) == 1 else "“A: line” or “B: line”"
                errors.append(f"Line {number} “{_short(raw)}” has no speaker. Write it as {example}.")
            else:
                example = "“A: 대사”" if len(cast) == 1 else "“A: 대사” 또는 “B: 대사”"
                errors.append(f"{number}번째 줄 “{_short(raw)}”에 말하는 사람 표시가 없어요. {example}처럼 써 주세요.")
            continue
        speaker, text = match.group(1).upper(), match.group(2)
        if speaker not in cast:
            errors.append(_m(
                lang,
                f"{number}번째 줄 “{_short(raw)}”: {speaker}는 이 장면에 없는 사람이에요. "
                f"{len(cast)}명 장면에서는 {_cast_phrase(cast)} 쓸 수 있어요.",
                f"Line {number} “{_short(raw)}”: speaker {speaker} is not in this scene. "
                f"A {len(cast)}-person scene can use {_cast_phrase(cast, 'en')}.",
            ))
            continue
        if not text:
            errors.append(_m(lang, f"{number}번째 줄에 대사가 없어요. “{speaker}:” 뒤에 대사를 적어 주세요.",
                             f"Line {number} has no words. Write the line after “{speaker}:”."))
            continue
        lines.append(Line(f"L{len(lines) + 1}", speaker, text, raw.strip(), number))

    if errors:
        return [], errors
    if not lines:
        return [], [EMPTY_DIALOGUE[lang]]
    return lines, []


def snapshot(cast_count: int, dialogue: str, location: str, intention: str) -> tuple:
    """A comparable fingerprint of the form. Whitespace differences are ignored."""
    body = tuple(raw.strip() for raw in dialogue.replace("\r\n", "\n").split("\n") if raw.strip())
    return (int(cast_count), body, location.strip(), intention.strip())


def _text_ok(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _check_drawing_hints(tag: str, shot: dict, roles: dict, lang: str = "ko") -> list[str]:
    """`gaze`, `actions` and `props` are optional, but when they are present the drawing relies on them."""
    problems: list[str] = []
    for key, allowed in (("gaze", GAZE_TARGETS), ("actions", ACTIONS)):
        value = shot.get(key)
        if value is None:
            continue
        if not isinstance(value, dict):
            problems.append(_m(lang, f"{tag}: {key}가 객체가 아닙니다.", f"{tag}: {key} is not an object."))
            continue
        for char, choice in value.items():
            if char not in roles:
                problems.append(_m(lang, f"{tag}: {key}에 이 샷에 나오지 않는 인물({char!r})이 있습니다.",
                                   f"{tag}: {key} names a character who is not in this shot ({char!r})."))
            if choice not in allowed:
                problems.append(_m(lang, f"{tag}: {key}의 값({choice!r})을 쓸 수 없습니다. 가능한 값: {', '.join(allowed)}.",
                                   f"{tag}: {key} value {choice!r} is not allowed. Allowed: {', '.join(allowed)}."))
    props = shot.get("props")
    if props is not None and not (isinstance(props, list) and all(isinstance(x, str) for x in props)):
        problems.append(_m(lang, f"{tag}: props가 문자열 목록이 아닙니다.", f"{tag}: props is not a list of strings."))
    return problems


def _check_compare(tag: str, shot: dict, angles, lang: str = "ko") -> list[str]:
    """Optional "compare" field: {other angle id: what changes with that angle}.

    It explains the Compare angles view. Only the two angles that the shot does not use are allowed."""
    if "compare" not in shot:
        return []
    compare = shot["compare"]
    if not isinstance(compare, dict):
        return [_m(lang, f"{tag}: compare가 객체가 아닙니다.", f"{tag}: compare is not an object.")]
    problems = []
    for angle_id, note in compare.items():
        if angle_id not in angles:
            problems.append(_m(lang, f"{tag}: compare에 알 수 없는 앵글 ID({angle_id!r})가 있습니다.",
                               f"{tag}: compare has an unknown angle ID ({angle_id!r})."))
        elif angle_id == shot.get("angle_id"):
            problems.append(_m(lang, f"{tag}: compare에는 이 샷의 앵글이 아닌 다른 앵글만 쓸 수 있습니다.",
                               f"{tag}: compare may only use the angles this shot does not use."))
        if not _text_ok(note):
            problems.append(_m(lang, f"{tag}: compare의 {angle_id} 설명이 비어 있습니다.",
                               f"{tag}: the compare text for {angle_id} is empty."))
    return problems


def validate_model_output(data, lines: list[Line], cast: list[str], templates: dict, angles: dict,
                          lang: str = "ko") -> list[str]:
    """Return a list of problems. An empty list means the output can be shown.

    `templates` and `angles` map id -> catalog entry.
    """
    problems: list[str] = []
    if not isinstance(data, dict):
        return [_m(lang, "응답이 JSON 객체가 아닙니다.", "The reply is not a JSON object.")]

    shots = data.get("shots")
    if not isinstance(shots, list) or len(shots) != SHOT_COUNT:
        got = len(shots) if isinstance(shots, list) else _m(lang, "없음", "none")
        problems.append(_m(lang, f"샷이 정확히 {SHOT_COUNT}개여야 하는데 {got}개입니다.",
                           f"There must be exactly {SHOT_COUNT} shots, but there are {got}."))
        shots = shots if isinstance(shots, list) else []

    used_ids: list[str] = []
    for i, shot in enumerate(shots, start=1):
        tag = _m(lang, f"샷 {i}", f"Shot {i}")
        if not isinstance(shot, dict):
            problems.append(_m(lang, f"{tag}: 객체가 아닙니다.", f"{tag}: not an object."))
            continue

        template = templates.get(shot.get("template_id"))
        if template is None:
            problems.append(_m(lang, f"{tag}: 알 수 없는 구도 템플릿 ID({shot.get('template_id')!r})입니다.",
                               f"{tag}: unknown template ID ({shot.get('template_id')!r})."))

        if shot.get("angle_id") not in angles:
            problems.append(_m(lang, f"{tag}: 알 수 없는 앵글 ID({shot.get('angle_id')!r})입니다.",
                               f"{tag}: unknown angle ID ({shot.get('angle_id')!r})."))

        focus = shot.get("angle_focus")
        if focus is not None and focus not in cast:
            problems.append(_m(lang, f"{tag}: angle_focus({focus!r})가 등장인물에 없습니다.",
                               f"{tag}: angle_focus ({focus!r}) is not a character in this scene."))

        roles = shot.get("roles")
        if not isinstance(roles, dict):
            problems.append(_m(lang, f"{tag}: roles가 객체가 아닙니다.", f"{tag}: roles is not an object."))
        else:
            for char in roles:
                if char not in cast:
                    problems.append(_m(lang, f"{tag}: 등장인물에 없는 인물({char!r})이 있습니다.",
                                       f"{tag}: {char!r} is not a character in this scene."))
            if template is not None:
                values = list(roles.values())
                for role in values:
                    if role not in template["roles"]:
                        problems.append(_m(lang, f"{tag}: 이 템플릿에 없는 역할({role!r})입니다.",
                                           f"{tag}: the template has no role {role!r}."))
                if len(set(values)) != len(values):
                    problems.append(_m(lang, f"{tag}: 같은 역할이 두 번 쓰였습니다.", f"{tag}: a role is used twice."))
                for needed in template["required_roles"]:
                    if needed not in values:
                        problems.append(_m(lang, f"{tag}: 필요한 역할({needed})이 빠졌습니다.",
                                           f"{tag}: the required role {needed} is missing."))

        problems.extend(_check_drawing_hints(tag, shot, roles if isinstance(roles, dict) else {}, lang))
        problems.extend(_check_compare(tag, shot, angles, lang))

        for field in SHOT_TEXT_FIELDS:
            if not _text_ok(shot.get(field)):
                problems.append(_m(lang, f"{tag}: {field}가 비어 있습니다.", f"{tag}: {field} is empty."))

        ids = shot.get("dialogue_line_ids")
        if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids):
            problems.append(_m(lang, f"{tag}: dialogue_line_ids가 문자열 목록이 아닙니다.",
                               f"{tag}: dialogue_line_ids is not a list of strings."))
        else:
            used_ids.extend(ids)

    expected = [line.id for line in lines]
    if used_ids != expected:
        problems.append(_m(lang, f"대사 ID가 원래 대사와 맞지 않습니다. 기대: {expected}, 응답: {used_ids}.",
                           f"The line IDs do not match the dialogue. Expected {expected}, got {used_ids}."))

    suggestions = data.get("suggestions")
    for slot in ("before", "after"):
        item = suggestions.get(slot) if isinstance(suggestions, dict) else None
        if not isinstance(item, dict):
            problems.append(_m(lang, f"AI 연출 제안({slot})이 없습니다.", f"The {slot} suggestion is missing."))
            continue
        if item.get("kind") not in ("action", "dialogue"):
            problems.append(_m(lang, f"AI 연출 제안({slot}): kind는 action 또는 dialogue여야 합니다.",
                               f"The {slot} suggestion: kind must be action or dialogue."))
        for field in ("text", "effect"):
            if not _text_ok(item.get(field)):
                problems.append(_m(lang, f"AI 연출 제안({slot}): {field}가 비어 있습니다.",
                                   f"The {slot} suggestion: {field} is empty."))

    assumptions = data.get("assumptions", [])
    if not isinstance(assumptions, list) or not all(isinstance(x, str) for x in assumptions):
        problems.append(_m(lang, "assumptions가 문자열 목록이 아닙니다.", "assumptions is not a list of strings."))

    return problems


def dialogue_for_shot(shot: dict, lines: list[Line]) -> list[Line]:
    """Look up the user's own lines by ID. The model never supplies dialogue text."""
    by_id = {line.id: line for line in lines}
    return [by_id[i] for i in shot["dialogue_line_ids"] if i in by_id]
