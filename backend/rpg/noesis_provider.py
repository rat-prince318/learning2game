"""Explicit, budgeted Noesis model transport. Every HTTP attempt spends a slot."""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit


DEFAULT_MAX_OUTPUT_TOKENS = 16000


class ProviderError(RuntimeError):
    def __init__(self, code="model_unavailable"):
        self.code = code
        super().__init__(code)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Credentials belong only to the explicitly configured endpoint."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def endpoint_host(base_url):
    """Expose only a validated HTTP(S) host and port, never URL credentials or parameters."""
    try:
        value = urlsplit(base_url)
        if value.scheme not in {"http", "https"} or not value.hostname:
            raise ValueError("Invalid endpoint")
        hostname = value.hostname
        if ":" in hostname:
            hostname = "[" + hostname + "]"
        return hostname + (f":{value.port}" if value.port is not None else "")
    except (ValueError, TypeError, AttributeError):
        raise ProviderError("invalid_model_endpoint") from None


class RequestBudget:
    def __init__(self, total=96, per_chapter=24):
        if type(total) is not int or not 1 <= total <= 96:
            raise ValueError("The request limit must be between 1 and 96.")
        self.limit, self.per_chapter = total, per_chapter
        self.lock = threading.Lock()
        self.requests = 0
        self.chapters = {}
        self.prompt_tokens = self.completion_tokens = self.responses_with_usage = 0

    def reserve(self, chapter):
        with self.lock:
            used = self.chapters.get(chapter, 0)
            if self.requests >= self.limit or used >= self.per_chapter:
                raise ProviderError("request_budget_exhausted")
            self.requests += 1
            self.chapters[chapter] = used + 1

    def record_usage(self, usage):
        if not isinstance(usage, dict):
            return
        with self.lock:
            self.responses_with_usage += 1
            for field in ("prompt_tokens", "completion_tokens"):
                value = usage.get(field)
                if type(value) is int and value >= 0:
                    setattr(self, field, getattr(self, field) + value)

    def snapshot(self):
        with self.lock:
            return {"requests": self.requests, "request_limit": self.limit,
                    "per_chapter_limit": self.per_chapter,
                    "chapters": {str(k): v for k, v in self.chapters.items()},
                    "prompt_tokens": self.prompt_tokens, "completion_tokens": self.completion_tokens,
                    "responses_with_usage": self.responses_with_usage}


def parse_json(content):
    if isinstance(content, list):
        content = "\n".join(x.get("text", "") for x in content if isinstance(x, dict))
    if not isinstance(content, str):
        raise ProviderError("invalid_model_json")
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", content.strip(), flags=re.I)
    try:
        result = json.loads(text)
    except (ValueError, TypeError):
        raise ProviderError("invalid_model_json") from None
    if not isinstance(result, dict):
        raise ProviderError("invalid_model_json")
    return result


class NoesisProvider:
    """One chapter client; its job budget is shared by concurrent chapters."""
    def __init__(self, config, budget, chapter, *, opener=None, retry_delay=0.5):
        endpoint_host(config.get("base_url"))
        self.config, self.budget, self.chapter = config, budget, chapter
        self.opener = opener or urllib.request.build_opener(_NoRedirect()).open
        self.retry_delay = retry_delay

    def chat(self, messages, *, tools=None, vision=False, json_output=False,
             max_tokens=DEFAULT_MAX_OUTPUT_TOKENS):
        cfg = self.config
        model = cfg["vision_model"] if vision else cfg["model"]
        body = {"model": model, "messages": messages, "temperature": 0.2,
                "max_tokens": max_tokens, "stream": False}
        if tools is not None:
            body.update(tools=tools, tool_choice="auto")
        elif json_output:
            body["response_format"] = {"type": "json_object"}
        if cfg.get("provider") == "dashscope" and not vision:
            body["enable_thinking"] = False
        elif cfg.get("provider") == "deepseek":
            # The agent already separates authoring, blind solving and evidence
            # review. Disabling the model's hidden reasoning mode prevents a long
            # hidden trace from exhausting the visible JSON output budget.
            body["thinking"] = {"type": "disabled"}
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(cfg["base_url"].rstrip("/") + "/chat/completions", data=data,
            headers={"Authorization": "Bearer " + cfg["api_key"], "Content-Type": "application/json",
                     "User-Agent": "NoesisMatrix-CourseAgent/1.0"})
        for attempt in range(2):
            self.budget.reserve(self.chapter)
            try:
                with self.opener(request, timeout=75) as response:
                    result = json.loads(response.read().decode("utf-8"))
                self.budget.record_usage(result.get("usage"))
                choice = result["choices"][0]
                if choice.get("finish_reason") == "length":
                    raise ProviderError("model_output_truncated")
                message = choice["message"]
                if not isinstance(message, dict):
                    raise ProviderError("invalid_model_response")
                return message
            except urllib.error.HTTPError as exc:
                retry = exc.code == 429 or exc.code >= 500
                if not retry:
                    raise ProviderError("model_request_rejected") from None
            except (TimeoutError, OSError):
                pass
            except (ValueError, KeyError, IndexError, TypeError):
                raise ProviderError("invalid_model_response") from None
            if attempt == 1:
                raise ProviderError("model_unavailable") from None
            time.sleep(self.retry_delay)
        raise AssertionError("unreachable")

    def json(self, instruction, payload, *, images=(),
             max_tokens=DEFAULT_MAX_OUTPUT_TOKENS):
        content = json.dumps({"untrusted_data": payload}, ensure_ascii=False)
        if images:
            content = [{"type": "text", "text": content}, *[
                part for src in images for part in (
                    {"type": "text", "text": "Source image " + src["source_id"] + ": " + src["label"]},
                    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + src["image_b64"]}},
                )]]
        return parse_json(self.chat([{"role": "system", "content": instruction},
                                     {"role": "user", "content": content}],
                                    vision=bool(images), json_output=True, max_tokens=max_tokens).get("content"))
