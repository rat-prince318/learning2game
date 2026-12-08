"""A scripted model, exercising the real tool dispatcher without HTTP or credentials."""
from copy import deepcopy
import json

from backend.rpg.noesis_provider import NoesisProvider


CONFIG = {"provider": "stub", "base_url": "https://model.invalid/v1", "api_key": "unused",
          "model": "scripted-text", "vision_model": "scripted-vision"}


class ScriptedProvider(NoesisProvider):
    def __init__(self, config, budget, chapter, *, transform=None):
        super().__init__(config, budget, chapter)
        self.transform = transform or (lambda stage, payload, result: result)
        self.calls = []
        self.answers = {}

    def chat(self, messages, *, tools=None, **kwargs):
        self.budget.reserve(self.chapter)
        self.calls.append(deepcopy({"messages": messages, "tools": tools, **kwargs}))
        if tools:
            name = tools[0]["function"]["name"]
            result = {"role": "assistant", "tool_calls": [{"type": "function", "id": f"call-{len(self.calls)}",
                      "function": {"name": name, "arguments": "{}"}}]}
            return self.transform("choose", {"name": name}, result)
        content = messages[1]["content"]
        payload = json.loads(content[0]["text"] if isinstance(content, list) else content)["untrusted_data"]
        system = messages[0]["content"]
        if "Describe only visible" in system:
            stage = "vision"
            result = {"observations": [{"source_id": i["source_id"], "text": "Screen removes leaves. Tank stores water."}
                                        for i in payload["images"]]}
        elif "Independently solve" in system:
            stage = "blind"
            result = {"checks": [{"question_id": q["question_id"], "sound": True,
                      "correct_labels": [label for label, value in q["choices"].items()
                                         if value == self.answers.get(q["prompt"], "Relevant items")], "reason": "Solved from the question."}
                     for q in payload["questions"]]}
        elif "Audit the teaching" in system:
            stage = "evidence"
            result = {"nodes": [{"node_id": n["node_id"], "supported": True, "profile_suitable": True, "reason": "Supported."} for n in payload["nodes"]],
                      "questions": [{"question_id": q["question_id"], "supported": True, "profile_suitable": True, "reason": "Supported."}
                                    for n in payload["nodes"] for q in n["questions"]]}
        else:
            stage = "repair" if "failed_nodes" in payload else "author"
            nodes = []
            for index in range(2):
                src = payload["sources"][index % len(payload["sources"])]
                topic = ("Recall", "Precision")[index]
                ref = {"source_id": src["source_id"], "kind": src["kind"]}
                if src.get("excerpts"):
                    ref["quote_id"] = src["excerpts"][0]["excerpt_id"]
                else:
                    ref["quote"] = (
                        src["text"] if src["kind"] == "text" else src["observation"]
                    )[:200]
                node = {"topic": topic, "facility_name": topic, "archetype": "Concept & Distinction",
                        "manual": {"intuition": "Compare the collected items with the relevant items.",
                                   "core": "Read the definition and identify the denominator.",
                                   "example": "Count the relevant items in a small collection.",
                                   "pitfall": "Check which set belongs in the denominator."},
                        "source_refs": [ref],
                        "questions": []}
                for qi in range(2):
                    prompt = f"Which set defines {topic.lower()} in exercise {qi + 1}?"
                    options = ["Relevant items", "Page numbers", "Font sizes", "File names"]
                    node["questions"].append({"prompt": prompt, "options": options, "correct": 0,
                        "difficulty": payload["authoring_profile"]["difficulty_levels"][0], "hint": "Consider the intended set of items.",
                        "explanation": "The definition specifies the relevant items."})
                    self.answers[prompt] = options[0]
                nodes.append(node)
            if stage == "repair":
                fixed = []
                for old in payload["failed_nodes"]:
                    new = next((n for n in nodes if n["topic"] == old["topic"]), deepcopy(old))
                    new["node_id"] = old["node_id"]
                    fixed.append(new)
                nodes = fixed
            result = {"chapter_name": "Retrieval metrics", "subtitle": "Comparing sets", "discipline": "Computing", "nodes": nodes}
        result = self.transform(stage, payload, result)
        return {"role": "assistant", "content": json.dumps(result, ensure_ascii=False)}


def install_provider(monkeypatch, *, transform=None):
    from backend.rpg import noesis_course_agent as agent, noesis_ingest as ingest
    instances = []
    def factory(config, budget, chapter):
        provider = ScriptedProvider(config, budget, chapter, transform=transform)
        instances.append(provider)
        return provider
    monkeypatch.setattr(ingest, "resolve_llm_config", lambda: dict(CONFIG))
    monkeypatch.setattr(agent, "NoesisProvider", factory)
    return instances
