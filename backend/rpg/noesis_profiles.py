"""Stable teaching goals derived from the existing Noesis faction selection."""

from copy import deepcopy


_PROFILES = {
    "lumina": {
        "id": "preview",
        "faction_id": "lumina",
        "title_zh": "预习",
        "title_en": "Preview",
        "objective": (
            "Introduce the supplied material to a learner seeing these concepts for the first time. "
            "Explain the necessary prerequisites and notation, build a concrete intuition, and use "
            "one-step examples whose premises are supported by the material."
        ),
        "question_focus": (
            "Check recognition of the core concept and a simple one-step application. "
            "Use explicit givens and direct wording; require no unstated prior course knowledge."
        ),
        "difficulty_levels": ["easy", "medium"],
    },
    "axiom": {
        "id": "study",
        "faction_id": "axiom",
        "title_zh": "精学",
        "title_en": "Deep study",
        "objective": (
            "Explain how the supplied mechanisms or methods work, connect their intermediate steps, "
            "and make assumptions and conditions explicit. Work through a standard application "
            "using only supported concepts and evidence."
        ),
        "question_focus": (
            "Check a mechanism or reasoning step and a standard application. Ask the learner to "
            "use the method, with all required premises in the question or supplied notes."
        ),
        "difficulty_levels": ["medium"],
    },
    "arbiter": {
        "id": "review",
        "faction_id": "arbiter",
        "title_zh": "复习",
        "title_en": "Revision",
        "objective": (
            "Consolidate the supplied material for a learner already familiar with its basic terms. "
            "Focus on supported distinctions, common confusions, boundary conditions and combinations "
            "of concepts. Give concise reminders and explain why competing interpretations fail."
        ),
        "question_focus": (
            "Check a meaningful distinction or boundary and an application that combines supported "
            "facts. Keep every question self-contained and make distractors plausible; do not "
            "create difficulty by withholding a premise or using ambiguous language."
        ),
        "difficulty_levels": ["medium", "hard"],
    },
}


def authoring_profile(faction_id: str) -> dict:
    """Return an independent host-owned profile; switching factions does not rewrite a course."""
    if faction_id not in _PROFILES:
        raise ValueError("Unknown Noesis faction.")
    return deepcopy(_PROFILES[faction_id])
