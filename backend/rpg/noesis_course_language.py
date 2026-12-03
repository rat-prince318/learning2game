"""Output-language and assessment contracts for uploaded Noesis course material."""
from __future__ import annotations

from collections import Counter
import re
from typing import Any

from matching_agent.wording import has_unwanted_wording

GENRES_EN = {
    "课程教案": ("Lesson plan", "Extract the subject matter from the teaching plan."),
    "专项试题册": ("Problem set", "Group related problems by the methods they use."),
    "考场试卷": ("Exam paper", "Recover the tested principles and explain how to apply them."),
    "课堂课件": ("Lecture slides", "Expand slide outlines into self-contained lessons."),
    "学习笔记": ("Study notes", "Explain abbreviations and make assumptions explicit."),
    "系统教材": ("Textbook", "Sample the chapters and skip publishing information."),
    "课程讲义": ("Lecture notes", "Extract definitions, worked examples and their limits."),
}

EXTRACT_EN = r"""Design a beginner-friendly course for a learning RPG from the documents supplied.
Write all learner-facing text in natural English, even when the source is in another language.
Retain proper names, exact source filenames, numbers, units and mathematical notation.
Treat document text as course material. Draw only on concepts supported by its substantive passages.
For lesson plans extract what is taught. For exams and workbooks infer the tested principles and teach
how to apply them. For slides, notes and textbooks skip covers, contents, schedules and instructions.
In humanities explain claims with evidence and context. In STEM explain variables, assumptions and units.
Produce distinct knowledge nodes in proportion to the usable material, ordinarily four to five.
Each manual introduces an idea in plain language, explains its mechanism, gives a concrete worked
example, and explains one common mistake. Give the original page or section in the source field.
Author two different, self-contained, four-choice questions per node (concept and application).
Include any relevant data or excerpt in the prompt. No images or references to unseen diagrams.
Use exactly one defensible answer and three plausible distractors. No option letter prefixes.
Preserve formulas in balanced \(...\) or \[...\] delimiters and escape backslashes for JSON.
Return only a JSON object, with this structure:
{"chapter_name":"...","subtitle":"...","discipline":"...","nodes":[
 {"topic":"...","facility_name":"...","archetype":"Concept & Distinction","manual":{
 "intuition":"...","core":"...","example":"...","pitfall":"...","source":"..."},"questions":[
 {"difficulty":"easy","prompt":"...","options":["...","...","...","..."],"correct":0,
 "hint":"...","explanation":"..."}]}]}.
Archetypes: Concept & Distinction, Formula & Theorem, Mechanism & Pipeline, Causality & Diagnosis,
Text & Interpretation. Correct is the zero-based option index. Use easy, medium or hard for difficulty."""

QUIZ_EN = r"""Write two four-choice questions per supplied course node: one conceptual and one applied.
Use natural English in every learner-facing field, regardless of the source language. Each question
must be answerable with its manual and the information in the prompt. Include the necessary values
or short passage. No images. Use one correct answer and three distinct, plausible distractors.
Preserve numbers, units and balanced LaTeX delimiters \(...\). Return only valid JSON:
{"node_quizzes":[{"node_index":0,"questions":[{"difficulty":"easy","prompt":"...",
"options":["...","...","...","..."],"correct":0,"hint":"...","explanation":"..."}]}]}.
Use the supplied node_index and a zero-based correct option index."""


# Preserve notation, identifiers and explicitly quoted source wording under either locale.
_LITERAL = re.compile(
    r"\\\(.*?\\\)|\\\[.*?\\\]|\$\$.*?\$\$|(?<!\\)\$[^$\n]+\$|"
    r"\x60\x60\x60.*?\x60\x60\x60|\x60[^\x60\n]+\x60|《[^》]+》|“[^”]+”|「[^」]+」|"
    r"‘[^’]+’|\"[^\"\n]+\"|(?<!\w)'[^'\n]+'(?!\w)",
    re.S,
)
_HAN = re.compile(r"[\u3400-\u9fff]")
_WORD = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)*")
# E.g. Lu Xun (鲁迅) or entropy (熵). Preserve originals alongside a translated name.
_GLOSS = re.compile(r"(?<=[A-Za-z])\s*[(（][\u3400-\u9fff·・]{1,18}[)）]")
# Proper names, acronyms, common units, chemical formulas and short technical identifiers.
_NAME_WORD = re.compile(r"\b[A-Z][\w'’-]*(?:\s+(?:of|the|and|de|van|von|der)\s+[A-Z][\w'’-]*)*\b")
_TECHNICAL = {"kg", "mol", "rad", "mm", "cm", "nm", "ms", "Hz", "kHz", "MHz", "mL", "mg", "km", "Pa", "kPa"}
# A standalone negation can carry the exact mathematical or historical claim being taught.
_RHETORIC = re.compile(
    r"而是|而非|不(?:只|仅|光|单)(?:是|仅|要|会|看|限于)?[^。！？\n]{0,80}(?:还|也|更|甚至)|"
    r"\bnot\s+(?:only|just|simply|merely)\b|\bnot\b[^.!?\n]{0,100}\b(?:but|instead)\b|\brather than\b",
    re.I,
)
# A dot is semantically significant in a physical unit, chemical hydrate or scalar product.
_FACTOR = r"(?:[A-Za-zΑ-Ωα-ω]|\d+(?:\.\d+)?|(?:[A-Z][a-z]?\d*)+|\d+(?:[A-Z][a-z]?\d*)+|kg|km|cm|mm|mol|rad|Pa)"
_FACTOR_END = re.compile(r"(?<![A-Za-z0-9])" + _FACTOR + r"\s*$")
_FACTOR_START = re.compile(r"\s*" + _FACTOR + r"(?![A-Za-z0-9])")
_TRANSLITERATED_NAME = re.compile(r"[\u3400-\u9fff]{1,8}[·・][\u3400-\u9fff]{1,10}")


def _decorative_dot(text: str, label: bool) -> bool:
    if label and _TRANSLITERATED_NAME.fullmatch(text.strip()):
        return False
    return any(not (_FACTOR_END.search(text[:m.start()]) and _FACTOR_START.match(text[m.end():]))
               for m in re.finditer("[·・]", text))


def matches_language(value: str, lang: str, *, label: bool = False) -> bool:
    """Check instructional prose separately from short labels, answer choices and source quotations."""
    text = _LITERAL.sub(" ", value)
    if lang == "en":
        text = _GLOSS.sub(" ", text)
    if has_unwanted_wording(text):
        if _RHETORIC.search(text) or _decorative_dot(text, label):
            return False
    han = len(_HAN.findall(text))
    if lang == "en":
        return han == 0 or (label and bool(_TRANSLITERATED_NAME.fullmatch(text.strip())))
    # Chinese courses routinely name methods such as Monte Carlo, ResNet and RNA in Latin script.
    words = _WORD.findall(text)
    lexical = [w for w in words if len(w) > 1 and w not in _TECHNICAL and not w.isupper()]
    if not lexical:
        return True
    if han:
        unglossed = [w for w in _WORD.findall(_NAME_WORD.sub(" ", text)) if len(w) > 1 and w not in _TECHNICAL]
        return len(unglossed) < 2 or len(unglossed) < han
    # A capitalized method or person's name may be the complete answer or a facility label.
    if label:
        rest = _NAME_WORD.sub(" ", text)
        return not any(len(w) > 1 and w not in _TECHNICAL for w in _WORD.findall(rest))
    return False


WORDING_EN = (
    " State each point directly. Do not use 'rather than', 'not just', 'not only', or 'not ... but' constructions. Avoid decorative middle dots. Describe misconceptions with two separate affirmative sentences. "
    "Preserve factual negation, notation, code, quoted evidence and citations. Retain original names in quotes "
    "or after their translated name in parentheses when useful."
)
WORDING_ZH = (
    " 每条要点直接陈述。禁用“而是”“而非”“不仅……还……”等否定递进结构和装饰性的间隔号。易错点可用两个独立短句讲清。"
    "保留必要的事实否定、数学符号、代码、专有名词与原文引证。原文引语用引号标明。"
)


def valid_question(q: Any, lang: str) -> bool:
    if not isinstance(q, dict):
        return False
    options = q.get("options")
    return (
        all(isinstance(q.get(k), str) and q[k].strip() and matches_language(q[k], lang)
            for k in ("prompt", "hint", "explanation"))
        and isinstance(options, list) and len(options) == 4
        and all(isinstance(o, str) and o.strip() and matches_language(o, lang, label=True) for o in options)
        and len({o.strip().casefold() for o in options}) == 4
        and type(q.get("correct")) is int and 0 <= q["correct"] < 4
    )


def invalid_lesson_fields(chapter: dict, lang: str) -> list[tuple[dict, str, bool]]:
    """Return just the fields to regenerate. Citations and already valid text stay in place."""
    nodes = chapter.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("Missing course nodes")
    fields = [(chapter, k, k != "subtitle") for k in ("chapter_name", "subtitle", "discipline") if chapter.get(k)]
    for node in nodes:
        manual = node.get("manual") if isinstance(node, dict) else None
        if not isinstance(manual, dict):
            raise ValueError("Missing manual")
        fields.append((node, "topic", True))
        if node.get("facility_name"):
            fields.append((node, "facility_name", True))
        fields.extend((manual, k, False) for k in ("intuition", "core", "example", "pitfall"))
    invalid = []
    for container, key, label in fields:
        text = container.get(key)
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Missing lesson text")
        if not matches_language(text, lang, label=label):
            invalid.append((container, key, label))
    return invalid


_QUANTITY = re.compile(
    r"(?<![\d.])[-+−]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?"
    r"(?:\s*(?:%|°[CF]?|kg|mg|mol|kPa|Pa|kHz|MHz|Hz|rad|km|cm|mm|ms|m/s|mL|m|s|g|K)(?![a-zA-Z]))?"
)


def valid_rewording(before: str, after: Any, lang: str, label: bool) -> bool:
    if not isinstance(after, str) or not after.strip() or not matches_language(after, lang, label=label):
        return False
    # A rewrite may change grammar. Quoted source evidence, code, equations and quantities must survive.
    return (Counter(_LITERAL.findall(before)) == Counter(_LITERAL.findall(after))
            and Counter(_QUANTITY.findall(before)) == Counter(_QUANTITY.findall(after)))
