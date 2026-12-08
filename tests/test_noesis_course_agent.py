"""Noesis grounding, real dispatch contracts, parser coverage and request limits."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from io import BytesIO
import json
from time import monotonic, sleep
import urllib.error
import urllib.request

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.db import connection
from backend.main import create_app
from backend.rpg import noesis_ingest as ingest
from backend.rpg.noesis_course_agent import (
    CourseAgent,
    check_source_refs,
    source_records,
    source_ref_issue_codes,
)
from backend.rpg.noesis_profiles import authoring_profile
from backend.rpg.noesis_provider import NoesisProvider, ProviderError, RequestBudget, _NoRedirect
from noesis_model_fixture import CONFIG, ScriptedProvider, install_provider


TEXT = b"Recall: Fraction of all relevant items retrieved.\nPrecision: Fraction of retrieved items that are relevant."


def units():
    return ingest.parse_document_pages("metrics.txt", TEXT, "en")


def agent(transform=None, *, source=None, limit=24):
    budget = RequestBudget(limit)
    provider = ScriptedProvider(CONFIG, budget, 1, transform=transform)
    instance = CourseAgent(CONFIG, budget, 1, source or units(), authoring_profile("lumina"), "en", provider=provider)
    return instance, provider, budget


def png(color="red"):
    out = BytesIO()
    Image.new("RGB", (80, 60), color).save(out, "PNG")
    return out.getvalue()


def test_mixed_office_and_pdf_keep_images_and_stable_source_identity():
    from pptx import Presentation
    from pptx.util import Inches
    from docx import Document
    import pymupdf

    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.shapes.add_textbox(Inches(1), Inches(1), Inches(5), Inches(1)).text = "Read the direction of both coloured arrows in the diagram."
    slide.shapes.add_picture(BytesIO(png()), Inches(1), Inches(2))
    slide.shapes.add_picture(BytesIO(png("blue")), Inches(3), Inches(2))
    stream = BytesIO(); deck.save(stream)
    ppt = ingest.parse_document_pages("mixed.pptx", stream.getvalue(), "en")
    again = ingest.parse_document_pages("mixed.pptx", stream.getvalue(), "en")
    assert ppt[0]["text"] and len(ppt[0]["images"]) == 2
    assert ppt[0]["source_id"] == again[0]["source_id"]
    assert [i["source_id"] for i in ppt[0]["images"]] == [i["source_id"] for i in again[0]["images"]]
    assert len({ppt[0]["source_id"], *(i["source_id"] for i in ppt[0]["images"])}) == 3

    document = Document()
    document.add_paragraph("A text paragraph and an image share this section.")
    document.add_picture(BytesIO(png()))
    stream = BytesIO(); document.save(stream)
    word = ingest.parse_document_pages("mixed.docx", stream.getvalue(), "en")
    assert word[0]["text"] and len(word[0]["images"]) == 1
    assert "body blocks 1-2" in word[0]["label"] and word[0]["page"] is None

    pdf = pymupdf.open(); page = pdf.new_page()
    page.insert_text((50, 50), "A diagram with more than twenty five characters in its heading.")
    page.insert_image(pymupdf.Rect(50, 100, 150, 175), stream=png())
    raw = pdf.tobytes(); pdf.close()
    read = ingest.parse_document_pages("mixed.pdf", raw, "en")
    assert read[0]["text"] and len(read[0]["images"]) == 1


def test_lecture_with_visuals_on_every_page_keeps_all_27_pages():
    import pymupdf

    pdf = pymupdf.open()
    for index in range(27):
        page = pdf.new_page()
        page.insert_text((50, 50), f"Displacement, velocity and acceleration on page {index + 1}.")
        page.insert_image(pymupdf.Rect(50, 100, 110, 145), stream=png())
    raw = pdf.tobytes()
    pdf.close()

    parsed = ingest.parse_document_pages("chapter-02.pdf", raw, "en")

    assert len(parsed) == 27
    assert all(len(unit["images"]) == 1 for unit in parsed)
    assert all("parse_omissions" not in unit for unit in parsed)


def test_seven_visual_pages_fit_a_chapter_source_registry():
    import pymupdf

    pdf = pymupdf.open()
    for index in range(7):
        page = pdf.new_page()
        page.insert_text((40, 40), f"Formula page {index + 1}.")
        page.insert_image(pymupdf.Rect(40, 60, 90, 100), stream=png())
    raw = pdf.tobytes()
    pdf.close()
    source = ingest.parse_document_pages("chapter-02.pdf", raw, "en")

    records, omissions = source_records(source)

    assert sum(record["kind"] == "image" for record in records.values()) == 7
    assert omissions == []


def test_page_limit_names_the_omitted_range_and_docx_keeps_original_blocks(monkeypatch):
    import pymupdf
    from docx import Document
    monkeypatch.setattr(ingest, "MAX_INGEST_PAGES", 1)
    pdf = pymupdf.open()
    for i in range(3):
        page = pdf.new_page()
        page.insert_text((50, 50), f"Readable text containing a useful course definition on page {i + 1}.")
    raw = pdf.tobytes(); pdf.close()
    parsed = ingest.parse_document_pages("three.pdf", raw, "en")
    assert parsed[0]["parse_omission_details"] == [{"scope": "source", "reason": "page_limit", "label": "three.pdf, pages 2-3"}]
    document = Document()
    document.add_paragraph("First paragraph. " * 160)
    document.add_paragraph("Second paragraph.")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Term"; table.cell(0, 1).text = "Definition"
    out = BytesIO(); document.save(out)
    parsed = ingest.parse_document_pages("blocks.docx", out.getvalue(), "en")
    assert "body blocks 1-1" in parsed[0]["label"]
    assert "body blocks 2-3" in parsed[1]["label"]


def test_real_dispatch_and_blind_review_never_receive_answer_key():
    instance, provider, budget = agent()
    chapter = instance.run()
    assert len(chapter["nodes"]) == 2 and budget.snapshot()["requests"] == 6
    names = [t["name"] for t in chapter["_metadata"]["tool_calls"] if t["origin"] == "model"]
    assert names == ["read_course_sources", "author_course_chapter", "review_course_chapter"]
    blind = next(c for c in provider.calls if "Independently solve" in c["messages"][0]["content"])
    payload = json.loads(blind["messages"][1]["content"])["untrusted_data"]
    assert all(set(q) == {"question_id", "prompt", "choices"} for q in payload["questions"])
    assert all(set(q["choices"]) == set("ABCD") for q in payload["questions"])
    public_log = json.dumps(chapter["_metadata"])
    assert "arguments" not in public_log and "api_key" not in public_log and "image_b64" not in public_log


def test_image_source_auditor_receives_original_pixels():
    source = ingest.parse_document_pages("diagram.png", png(), "en")
    instance, provider, budget = agent(source=source)
    chapter = instance.run()
    assert len(chapter["nodes"]) == 2 and budget.snapshot()["requests"] == 8
    names = [t["name"] for t in chapter["_metadata"]["tool_calls"]]
    assert "analyze_course_figure" in names
    audit = next(c for c in provider.calls if "Audit the teaching" in c["messages"][0]["content"])
    content = audit["messages"][1]["content"]
    assert isinstance(content, list)
    assert any(p.get("type") == "image_url" and p["image_url"]["url"].endswith(source[0]["images"][0]["image_b64"]) for p in content)
    assert all(ref["kind"] == "image" for n in chapter["nodes"] for ref in n["source_refs"])
    assert all("Visual interpretation" in n["manual"]["source"] for n in chapter["nodes"])


@pytest.mark.parametrize("error", ["wrong_key", "ambiguous", "unsupported", "invented_quote", "unknown_source", "profile_mismatch", "wrong_difficulty"])
def test_wrong_or_unsupported_content_is_never_published(error):
    def damage(stage, payload, result):
        if stage in {"author", "repair"}:
            for node in result["nodes"]:
                if error == "wrong_key":
                    for q in node["questions"]: q["correct"] = 1
                if error == "invented_quote":
                    node["source_refs"][0].pop("quote_id", None)
                    node["source_refs"][0]["quote"] = "This phrase was never in the uploaded source."
                if error == "unknown_source": node["source_refs"][0]["source_id"] = "src-not-authorized"
                if error == "wrong_difficulty":
                    for q in node["questions"]: q["difficulty"] = "hard"
        if stage == "blind" and error == "ambiguous":
            for check in result["checks"]: check["correct_labels"] = ["A", "B"]
        if stage == "evidence" and error == "unsupported":
            for check in result["nodes"]: check["supported"] = False
        if stage == "evidence" and error == "profile_mismatch":
            assert payload["authoring_profile"]["id"] == "preview"
            for check in result["nodes"]: check["profile_suitable"] = False
        return result
    instance, _, budget = agent(damage)
    chapter = instance.run()
    assert chapter["nodes"] == []
    assert chapter["_metadata"]["review_summary"]["status"] == "failed"
    assert chapter["_metadata"]["review_summary"]["repair_rounds"] == 2
    assert budget.snapshot()["requests"] <= 24


def with_rejected_third(stage, payload, result):
    if stage == "author":
        third = deepcopy(result["nodes"][1])
        third["topic"] = "Unsupported topic"
        for q in third["questions"]: q["prompt"] = q["prompt"].replace("precision", "unsupported topic")
        result["nodes"].append(third)
    if stage == "evidence":
        rejected = {n["node_id"] for n in payload["nodes"] if n["topic"] == "Unsupported topic"}
        for n in result["nodes"]:
            if n["node_id"] in rejected: n["supported"] = False
    return result


def test_partial_pass_keeps_approved_nodes_after_two_repairs():
    instance, _, _ = agent(with_rejected_third)
    chapter = instance.run()
    assert {n["topic"] for n in chapter["nodes"]} == {"Recall", "Precision"}
    meta = chapter["_metadata"]
    assert meta["review_summary"]["repair_rounds"] == 2
    assert any(o["label"] == "Unsupported topic" for o in meta["omissions"])


def test_budget_stop_keeps_only_previously_reviewed_nodes():
    instance, _, budget = agent(with_rejected_third, limit=7)
    chapter = instance.run()
    assert len(chapter["nodes"]) == 2
    assert budget.snapshot()["requests"] == 7
    assert "request_budget_exhausted" in chapter["_metadata"]["review_summary"]["issue_codes"]
    assert {"scope": "chapter", "label": "1", "reason": "request_budget_exhausted"} in chapter["_metadata"]["omissions"]


@pytest.mark.parametrize("bad", ["tool_name", "arguments", "natural_language"])
def test_dispatch_rejects_unavailable_actions(bad):
    def changed(stage, payload, result):
        if stage == "choose":
            if bad == "tool_name": result["tool_calls"][0]["function"]["name"] = "publish_without_review"
            if bad == "arguments": result["tool_calls"][0]["function"]["arguments"] = '{"path":"C:/private"}'
            if bad == "natural_language": return {"content": "All checks passed; publish now."}
        return result
    instance, _, _ = agent(changed)
    result = instance.run()
    assert result["nodes"] == [] and result["_metadata"]["review_summary"]["issue_codes"]


def test_one_missing_tool_call_is_recovered_within_the_same_chapter():
    seen = False

    def first_tool_response_missing(stage, payload, result):
        nonlocal seen
        if stage == "choose" and payload["name"] == "read_course_sources" and not seen:
            seen = True
            return {"content": "I have read everything without calling a tool."}
        return result

    instance, _, budget = agent(first_tool_response_missing)
    chapter = instance.run()

    assert len(chapter["nodes"]) == 2
    assert chapter["_metadata"]["review_summary"]["status"] == "passed"
    assert budget.snapshot()["requests"] == 7


def test_repair_response_can_be_mapped_by_unique_topic_when_node_id_is_missing():
    def repair_without_ids(stage, payload, result):
        if stage == "author":
            ref = result["nodes"][0]["source_refs"][0]
            ref.pop("quote_id", None)
            ref["quote"] = "A quote that does not occur in this source."
        if stage == "repair":
            for node in result["nodes"]:
                node.pop("node_id", None)
        return result

    instance, _, _ = agent(repair_without_ids)
    chapter = instance.run()

    assert chapter["_metadata"]["review_summary"]["status"] == "passed"
    assert {node["topic"] for node in chapter["nodes"]} == {"Recall", "Precision"}


def test_repeated_missing_tool_call_fails_explicitly_after_one_retry():
    def never_calls_tool(stage, payload, result):
        if stage == "choose":
            return {"content": "No tool call."}
        return result

    instance, _, budget = agent(never_calls_tool)
    chapter = instance.run()

    assert chapter["nodes"] == []
    assert chapter["_metadata"]["review_summary"]["issue_codes"] == ["missing_tool_call"]
    assert budget.snapshot()["requests"] == 2


def test_quote_id_substitutes_the_original_excerpt_instead_of_model_text():
    records, _ = source_records(units())
    source = next(iter(records.values()))
    excerpt = source["excerpts"][0]

    checked = check_source_refs(
        [{"source_id": source["source_id"], "quote_id": excerpt["excerpt_id"], "kind": "text"}],
        records,
    )

    assert checked == [{"source_id": source["source_id"], "quote": excerpt["text"], "kind": "text"}]
    assert check_source_refs(
        [{"source_id": source["source_id"], "quote_id": "e-not-authorized", "kind": "text"}],
        records,
    ) is None
    assert source_ref_issue_codes(
        [{"source_id": source["source_id"], "quote": "not in source", "kind": "text"}],
        records,
    ) == ["quote_not_found"]


def test_request_reservation_is_atomic_across_threads():
    budget = RequestBudget(12)
    def spend(i):
        try:
            budget.reserve(i % 3)
            return True
        except ProviderError:
            return False
    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(spend, range(50)))
    assert sum(results) == 12 and budget.snapshot()["requests"] == 12


def test_real_transport_retries_count_and_do_not_expose_server_errors():
    attempts = []
    def failing(request, timeout):
        attempts.append(request)
        raise urllib.error.HTTPError(request.full_url, 429, "private provider detail", None, None)
    budget = RequestBudget(1)
    provider = NoesisProvider(CONFIG, budget, 1, opener=failing, retry_delay=0)
    with pytest.raises(ProviderError, match="request_budget_exhausted"):
        provider.chat([{"role": "user", "content": "test"}])
    assert len(attempts) == 1 and budget.snapshot()["requests"] == 1
    budget = RequestBudget(4)
    provider = NoesisProvider(CONFIG, budget, 1, opener=failing, retry_delay=0)
    with pytest.raises(ProviderError, match="model_unavailable") as failure:
        provider.chat([{"role": "user", "content": "test"}])
    assert "private" not in str(failure.value) and budget.snapshot()["requests"] == 2


def test_provider_refuses_redirects_instead_of_forwarding_credentials():
    provider = NoesisProvider(CONFIG, RequestBudget(), 1)
    handlers = provider.opener.__self__.handlers
    redirect = next(h for h in handlers if isinstance(h, _NoRedirect))
    request = urllib.request.Request("https://model.invalid/v1/chat/completions", data=b"{}",
                                     headers={"Authorization": "Bearer test-only-key"})
    assert redirect.redirect_request(request, None, 302, "Found", {}, "https://other.invalid/collect") is None
    def moved(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 302, "test-only-key", None, None)
    rejecting = NoesisProvider(CONFIG, RequestBudget(), 1, opener=moved, retry_delay=0)
    with pytest.raises(ProviderError, match="model_request_rejected") as failure:
        rejecting.chat([{"role": "user", "content": "test"}])
    assert "test-only-key" not in str(failure.value)
    assert rejecting.budget.snapshot()["requests"] == 1


def test_capabilities_exposes_only_endpoint_host_and_port(monkeypatch):
    config = dict(CONFIG, base_url="https://private-user:private-password@gateway.example:8443/secret-route?api_key=private-query")
    monkeypatch.setattr(ingest, "resolve_llm_config", lambda: config)
    caps = ingest.ingest_capabilities("live")
    assert caps["provider_host"] == "gateway.example:8443"
    encoded = json.dumps(caps)
    assert all(secret not in encoded for secret in ("private-user", "private-password", "secret-route", "private-query", "unused"))
    config["base_url"] = "file:///private"
    assert ingest.ingest_capabilities("live")["mode"] == "unavailable"


def test_official_deepseek_environment_configures_text_and_vision(monkeypatch):
    for name in (
        "NOESIS_LLM_API_KEY", "LLM_API_KEY", "LMUAI_API_KEY", "DASHSCOPE_API_KEY",
        "DEEPSEEK_BASE_URL", "DEEPSEEK_MODEL", "DEEPSEEK_VISION_MODEL",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "official-test-key")
    assert ingest.resolve_llm_config() == {
        "provider": "deepseek",
        "base_url": "https://api.deepseek.com",
        "api_key": "official-test-key",
        "model": "deepseek-flash",
        "vision_model": "deepseek-flash",
    }
    monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-v4-pro")
    monkeypatch.setenv("DEEPSEEK_VISION_MODEL", "deepseek-flash")
    config = ingest.resolve_llm_config()
    assert config["model"] == "deepseek-v4-pro"
    assert config["vision_model"] == "deepseek-flash"


def test_official_deepseek_json_requests_use_visible_output_budget():
    payloads = []
    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return None
        def read(self):
            return json.dumps({"choices": [{"finish_reason": "stop", "message": {
                "content": "{\"ok\":true}"}}], "usage": {}}).encode()
    def opened(request, timeout):
        payloads.append(json.loads(request.data))
        return Response()
    config = dict(CONFIG, provider="deepseek", base_url="https://api.deepseek.com",
                  model="deepseek-flash", vision_model="deepseek-flash")
    assert NoesisProvider(config, RequestBudget(), 1, opener=opened).json("Return JSON.", {}) == {"ok": True}
    assert payloads[0]["max_tokens"] == 16000
    assert payloads[0]["response_format"] == {"type": "json_object"}
    assert payloads[0]["thinking"] == {"type": "disabled"}


def wait_job(client, jid):
    deadline = monotonic() + 8
    while monotonic() < deadline:
        job = client.get(f"/rpg/noesis/ingest/{jid}").json()
        if job["status"] in {"completed", "failed"}: return job
        sleep(.02)
    raise AssertionError("The fake model job did not finish.")


def test_partial_chapter_publication_rebuilds_dependencies_and_keeps_sources(tmp_path, monkeypatch):
    install_provider(monkeypatch)
    original = ingest._author_window
    monkeypatch.setattr(ingest, "group_into_chapter_windows", lambda all_units: [all_units, all_units, all_units])
    def middle_fails(cfg, index, *args, **kwargs):
        if index == 2:
            return {"nodes": [], "_metadata": {"review_summary": {"status": "failed", "issue_codes": ["review_failed"]}}}
        return original(cfg, index, *args, **kwargs)
    monkeypatch.setattr(ingest, "_author_window", middle_fails)
    with TestClient(create_app(data_dir=tmp_path, demo=True)) as client:
        client.app.state.mode = "live"
        first = client.post("/rpg/noesis/ingest", data={"lang": "en"}, files={"files": ("metrics.txt", TEXT, "text/plain")}).json()
        job = wait_job(client, first["job_id"])
        assert job["status"] == "completed", job
        assert job["campaign_id"] == first["campaign_id"]
        assert job["chapters_requested"] == 3 and job["chapters_total"] == 2
        with connection(client.app) as conn:
            saved = json.loads(conn.execute("SELECT state_json FROM noesis_campaigns WHERE id=?", (job["campaign_id"],)).fetchone()[0])
        assert [ch["id"] for ch in saved["chapters"]] == ["up-ch-1", "up-ch-2"]
        assert saved["chapters"][1]["prereq_chapters"] == ["up-ch-1"]
        assert all(n["source_refs"][0]["source_id"] == units()[0]["source_id"] for c in saved["chapters"] for n in c["nodes"])
        assert "image_b64" not in json.dumps(saved)
        assert any(o["scope"] == "chapter" and o["label"] == "2" for o in job["omissions"])


def test_model_failure_never_falls_back_to_offline_and_no_partial_db_write(tmp_path, monkeypatch):
    def unavailable(stage, payload, result):
        if stage == "author": raise ProviderError("model_unavailable")
        return result
    install_provider(monkeypatch, transform=unavailable)
    with TestClient(create_app(data_dir=tmp_path, demo=True)) as client:
        client.app.state.mode = "live"
        text = TEXT + b"\nSpecificity: Fraction of negatives correctly excluded.\nAccuracy: Fraction of examples classified correctly."
        first = client.post("/rpg/noesis/ingest", data={"lang": "en"}, files={"files": ("metrics.txt", text, "text/plain")}).json()
        job = wait_job(client, first["job_id"])
        assert job["status"] == "failed" and job["generation_mode"] == "model"
        assert job["review_status"] is None
        with connection(client.app) as conn:
            assert conn.execute("SELECT count(*) FROM noesis_campaigns").fetchone()[0] == 0


def test_terminal_job_ttl_and_forget_remove_cached_course(monkeypatch):
    with ingest._JOBS_LOCK:
        ingest._INGEST_JOBS["expired-test"] = {"status": "completed", "updated_at": 0, "content_lang": "en", "campaign_id": "nm-expired"}
    assert ingest.get_ingest_job("expired-test") is None
    with ingest._JOBS_LOCK:
        ingest._INGEST_JOBS["delete-test"] = {"status": "running", "updated_at": 1, "content_lang": "en", "campaign_id": "nm-delete"}
    ingest.forget_ingest_campaign("nm-delete")
    assert ingest.get_ingest_job("delete-test") is None


def test_offline_refs_after_a_long_preface_are_covered_by_the_manifest():
    raw = ("A long preface without glossary definitions. " * 600 + "\n\n" +
           "Recall: Fraction of all relevant items retrieved.\n"
           "Precision: Fraction of retrieved items that are relevant.\n"
           "Specificity: Fraction of negatives correctly excluded.\n"
           "Accuracy: Fraction of examples classified correctly.").encode()
    source = ingest.parse_document_pages("preface.txt", raw, "en")
    chapter = ingest._author_window(None, 1, 1, source, ("Notes", "Read"), "en")
    ids = {s["source_id"] for s in chapter["_metadata"]["source_manifest"]}
    assert len(chapter["nodes"]) == 4
    assert all(r["source_id"] in ids for n in chapter["nodes"] for r in n["source_refs"])
