import json
import os
from io import BytesIO
from urllib.error import HTTPError, URLError

import pytest

from src.llm.client import LLMResponseError, LLMUnavailable, OpenAIClient
from src.llm.parser import confirm_plan, suggest_plan


COLUMNS = [
    {"name": "tarih", "type": "date"},
    {"name": "sehir", "type": "category"},
    {"name": "urun", "type": "category"},
    {"name": "adet", "type": "number"},
    {"name": "birim_fiyat", "type": "number"},
]
JANUARY = {"kind": "date", "start": "2025-01-01", "end": "2025-01-31"}
BASE_PLAN = {"chart_type": "pie", "group_by": "urun", "measure": "adet", "aggregation": "sum", "filters": {}}


@pytest.fixture(autouse=True)
def isolate_dotenv(monkeypatch, tmp_path):
    monkeypatch.setattr("src.llm.client.ENV_PATH", tmp_path / ".env")
    for name in (
        "LLM_ENABLED", "LLM_PROVIDER", "OPENAI_API_KEY", "OPENAI_MODEL",
        "OPENAI_CHAT_COMPLETIONS_URL", "DEEPSEEK_API_KEY", "DEEPSEEK_MODEL",
        "DEEPSEEK_CHAT_COMPLETIONS_URL", "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL",
        "ANTHROPIC_MESSAGES_URL", "LOCAL_LLM_MODEL", "LOCAL_LLM_URL",
    ):
        monkeypatch.delenv(name, raising=False)


class FakeClient:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def complete(self, system_prompt, payload):
        self.calls.append((system_prompt, payload))
        return json.dumps(self.response, ensure_ascii=False)


def update(**changes):
    return {"status": "update", "changes": changes}


def approve(result, current, columns=COLUMNS):
    assert result.status == "confirmation"
    assert result.plan == current
    confirmed = confirm_plan(result, columns, current, approved=True)
    assert confirmed.status == "updated"
    return confirmed


def test_clean_query_generates_requested_plan_and_inclusive_january():
    client = FakeClient(update(chart_type="pie", group_by="urun", measure="adet", aggregation="sum", filters={"tarih": JANUARY}))
    result = suggest_plan("Ocak 2025'te ürünlerin toplam satış adedi içindeki payını pasta grafikte göster", COLUMNS, {}, client)
    assert result.proposed_plan == {**BASE_PLAN, "filters": {"tarih": JANUARY}}
    assert approve(result, {}).plan == result.proposed_plan


def test_existing_chart_preserved_when_filling_missing_fields():
    original = {"chart_type": "pie"}
    client = FakeClient(update(group_by="urun", measure="adet", aggregation="sum"))
    result = suggest_plan("Satılan toplam adedi ürünlere göre dağıt", COLUMNS, original, client)
    assert approve(result, original).plan == {key: value for key, value in BASE_PLAN.items() if key != "filters"}
    assert original == {"chart_type": "pie"}


def test_followup_changes_only_the_requested_filter_then_chart():
    original = {**BASE_PLAN, "filters": {"sehir": {"kind": "category", "values": ["Ankara"]}}}
    filtered = approve(suggest_plan("Yalnızca Ocak 2025'i göster", COLUMNS, original, FakeClient(update(filters={"tarih": JANUARY}))), original)
    assert filtered.plan == {**original, "filters": {**original["filters"], "tarih": JANUARY}}
    changed = approve(suggest_plan("Çubuk grafiğe çevir", COLUMNS, filtered.plan, FakeClient(update(chart_type="bar"))), filtered.plan)
    assert changed.plan == {**filtered.plan, "chart_type": "bar"}
    assert original["filters"] == {"sehir": {"kind": "category", "values": ["Ankara"]}}


@pytest.mark.parametrize("query", ["Satış payını göster", "Mevcut seçimlerle çelişen isteği göster"])
def test_clarification_keeps_existing_plan_unchanged(query):
    client = FakeClient({"status": "clarification", "question": "Hangi ölçü kullanılsın?", "options": ["Adet", "Ciro"]})
    result = suggest_plan(query, COLUMNS, BASE_PLAN, client)
    assert result.status == "clarification"
    assert result.question == "Hangi ölçü kullanılsın?"
    assert result.options == ("Adet", "Ciro")
    assert result.plan == BASE_PLAN
    assert result.plan is not BASE_PLAN


def test_clarification_answer_can_be_sent_with_original_context():
    current = {"chart_type": "pie", "group_by": "urun", "filters": {}}
    original_query = "Satış payını ürünlere göre göster"
    first = suggest_plan(original_query, COLUMNS, current, FakeClient({
        "status": "clarification", "question": "Hangi ölçü?", "options": ["Adet", "Birim fiyat"]
    }))
    assert first.status == "clarification"
    assert first.plan == current

    context = {
        "ilk_sorgu": original_query, "soru": first.question,
        "secenekler": list(first.options), "yanit": "Adet",
    }
    client = FakeClient(update(measure="adet", aggregation="sum"))
    result = suggest_plan(json.dumps(context, ensure_ascii=False), COLUMNS, first.plan, client)

    assert json.loads(client.calls[0][1]["query"]) == context
    assert client.calls[0][1]["current_plan"] == current
    assert approve(result, current).plan == {**current, "measure": "adet", "aggregation": "sum"}
    assert first.plan == current


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Servis anlamsal belirsizliği modelden bağımsız doğrulamıyor.",
)
def test_ambiguous_measure_does_not_accept_a_valid_but_guessed_update():
    current = {"chart_type": "pie", "group_by": "urun", "filters": {}}
    client = FakeClient(update(measure="birim_fiyat", aggregation="sum"))
    result = suggest_plan("Satış payını ürünlere göre göster", COLUMNS, current, client)
    assert result.status == "clarification"
    assert result.question and len(result.options) >= 2
    assert result.plan == current


@pytest.mark.parametrize("extra_change", [
    {"chart_type": "bar"},
    {"measure": "birim_fiyat"},
])
def test_date_followup_requires_confirmation_for_unrequested_changes(extra_change):
    current = {**BASE_PLAN, "filters": {"sehir": {"kind": "category", "values": ["Ankara"]}}}
    changes = {"filters": {"tarih": JANUARY}, **extra_change}
    result = suggest_plan("Yalnızca Ocak 2025'i göster", COLUMNS, current, FakeClient(update(**changes)))
    assert result.status == "confirmation"
    assert result.plan == current
    assert result.proposed_plan == {
        **current, **extra_change, "filters": {**current["filters"], "tarih": JANUARY}
    }
    assert confirm_plan(result, COLUMNS, current, approved=False).plan == current


@pytest.mark.parametrize("response", [
    update(measure="uydurma"),
    update(measure="urun"),
    update(filters={"tarih": {"kind": "date", "start": "2025-02-31", "end": "2025-03-01"}}),
    update(filters={"tarih": {"kind": "date", "start": "2025-02-01", "end": "2025-01-31"}}),
    update(filters={"gizli": None}),
    update(chart_type="bogus"),
    update(chart_type=[]),
    update(aggregation={}),
    update(filters={"adet": {"kind": "number", "min": float("inf"), "max": 10}}),
    update(code="print('hi')"),
    {"status": "clarification", "question": "Hangisi?", "options": ["Tek seçenek"]},
])
def test_invalid_model_output_never_changes_current_plan(response):
    result = suggest_plan("Sorgu", COLUMNS, BASE_PLAN, FakeClient(response))
    assert result.status == "error"
    assert result.message
    assert result.plan == BASE_PLAN


def test_deleting_one_filter_keeps_other_filters_and_metadata():
    current = {**BASE_PLAN, "source_id": "v1", "filters": {
        "tarih": JANUARY, "sehir": {"kind": "category", "values": ["Ankara"]},
    }}
    result = suggest_plan("Tarih filtresini kaldır", COLUMNS, current, FakeClient(update(filters={"tarih": None})))
    assert approve(result, current).plan == {**current, "filters": {"sehir": current["filters"]["sehir"]}}
    assert current["filters"]["tarih"] == JANUARY


def test_only_allowed_profile_fields_and_plan_fields_reach_client():
    columns = [{**COLUMNS[0], "sample_values": ["gizli"], "unit": "gün"}]
    client = FakeClient(update(chart_type="bar"))
    result = suggest_plan("Çubuk", columns, {"internal_data": "gizli"}, client)
    assert approve(result, {"internal_data": "gizli"}, columns).status == "updated"
    payload = client.calls[0][1]
    assert payload["columns"] == [{"name": "tarih", "type": "date", "unit": "gün"}]
    assert payload["current_plan"] == {}


def test_disabled_and_missing_key_preserve_manual_plan(monkeypatch):
    monkeypatch.delenv("LLM_ENABLED", raising=False)
    result = suggest_plan("Sorgu", COLUMNS, BASE_PLAN)
    assert result.status == "unavailable"
    assert result.plan == BASE_PLAN
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_MODEL", "test")
    assert suggest_plan("Sorgu", COLUMNS, BASE_PLAN).status == "unavailable"


def test_loads_dotenv_without_modifying_process_environment(monkeypatch, tmp_path):
    for name in ("LLM_ENABLED", "OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_CHAT_COMPLETIONS_URL"):
        monkeypatch.delenv(name, raising=False)
    (tmp_path / ".env").write_text(
        "LLM_ENABLED=true\nOPENAI_API_KEY=example-key\nOPENAI_MODEL=example-model\n", encoding="utf-8"
    )
    client = OpenAIClient.from_env()
    assert client.api_key == "example-key"
    assert client.model == "example-model"
    assert "OPENAI_API_KEY" not in os.environ


def test_process_environment_takes_precedence_over_dotenv(monkeypatch, tmp_path):
    (tmp_path / ".env").write_text(
        "LLM_ENABLED=true\nOPENAI_API_KEY=file-key\nOPENAI_MODEL=file-model\n", encoding="utf-8"
    )
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("OPENAI_API_KEY", "env-key")
    monkeypatch.setenv("OPENAI_MODEL", "env-model")
    client = OpenAIClient.from_env()
    assert client.api_key == "env-key"
    assert client.model == "env-model"


def test_dotenv_can_leave_model_disabled(monkeypatch, tmp_path):
    monkeypatch.delenv("LLM_ENABLED", raising=False)
    (tmp_path / ".env").write_text("LLM_ENABLED=false\nOPENAI_API_KEY=example-key\n", encoding="utf-8")
    result = suggest_plan("Sorgu", COLUMNS, BASE_PLAN)
    assert result.status == "unavailable"
    assert result.plan == BASE_PLAN


def test_unavailable_client_preserves_plan():
    class Unavailable:
        def complete(self, system_prompt, payload):
            raise LLMUnavailable("Bağlantı yok")

    result = suggest_plan("Sorgu", COLUMNS, BASE_PLAN, Unavailable())
    assert (result.status, result.message, result.plan) == ("unavailable", "Bağlantı yok", BASE_PLAN)


def test_invalid_json_preserves_plan():
    class Invalid:
        def complete(self, system_prompt, payload):
            return "not JSON"

    result = suggest_plan("Sorgu", COLUMNS, BASE_PLAN, Invalid())
    assert result.status == "error"
    assert result.plan == BASE_PLAN


def test_http_endpoint_rejected():
    with pytest.raises(ValueError):
        OpenAIClient("key", "model", "http://example.test")


def test_invalid_endpoint_configuration_keeps_manual_plan(monkeypatch):
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    monkeypatch.setenv("OPENAI_MODEL", "model")
    monkeypatch.setenv("OPENAI_CHAT_COMPLETIONS_URL", "http://example.test")
    result = suggest_plan("Sorgu", COLUMNS, BASE_PLAN)
    assert result.status == "unavailable"
    assert result.plan == BASE_PLAN


def test_http_client_sends_structured_request(monkeypatch):
    requests = []

    def fake_urlopen(request, timeout):
        requests.append((request, timeout))
        return BytesIO(json.dumps({"choices": [{"message": {"content": '{"status":"update","changes":{"chart_type":"bar"}}'}}]}).encode())

    monkeypatch.setattr("src.llm.client.urlopen", fake_urlopen)
    client = OpenAIClient("key", "model", "https://example.test/completions")
    result = suggest_plan("Çubuk grafiğe çevir", COLUMNS, BASE_PLAN, client)
    assert approve(result, BASE_PLAN).plan == {**BASE_PLAN, "chart_type": "bar"}
    request, timeout = requests[0]
    body = json.loads(request.data)
    assert request.method == "POST"
    assert request.get_header("Authorization") == "Bearer key"
    assert timeout == 30
    assert body["response_format"] == {"type": "json_object"}
    assert json.loads(body["messages"][1]["content"])["query"] == "Çubuk grafiğe çevir"


def test_http_failure_preserves_plan(monkeypatch):
    def fail(request, timeout):
        raise URLError("unreachable")

    monkeypatch.setattr("src.llm.client.urlopen", fail)
    result = suggest_plan("Sorgu", COLUMNS, BASE_PLAN, OpenAIClient("key", "model"))
    assert result.status == "unavailable"
    assert result.plan == BASE_PLAN


@pytest.mark.parametrize("status_code", [400, 401, 403, 404, 429, 500])
def test_http_error_reports_status_without_exposing_response(monkeypatch, status_code):
    def fail(request, timeout):
        raise HTTPError(request.full_url, status_code, "private details", {}, BytesIO(b"private body"))

    monkeypatch.setattr("src.llm.client.urlopen", fail)
    result = suggest_plan("Sorgu", COLUMNS, BASE_PLAN, OpenAIClient("key", "model"))
    assert result.status == "unavailable"
    assert result.plan == BASE_PLAN
    assert f"HTTP {status_code}" in result.message
    assert "private" not in result.message


def test_malformed_http_response_preserves_plan(monkeypatch):
    monkeypatch.setattr("src.llm.client.urlopen", lambda request, timeout: BytesIO(b'{"choices": []}'))
    client = OpenAIClient("key", "model")
    with pytest.raises(LLMResponseError):
        client.complete("system", {})
    assert suggest_plan("Sorgu", COLUMNS, BASE_PLAN, client).status == "error"


@pytest.mark.parametrize(
    "provider,variables,endpoint,auth_header,auth_value,anthropic",
    [
        ("openai", {"OPENAI_API_KEY": "openai-key", "OPENAI_MODEL": "openai-model"},
         "https://api.openai.com/v1/chat/completions", "Authorization", "Bearer openai-key", False),
        ("deepseek", {"DEEPSEEK_API_KEY": "deepseek-key"},
         "https://api.deepseek.com/chat/completions", "Authorization", "Bearer deepseek-key", False),
        ("claude", {"ANTHROPIC_API_KEY": "claude-key", "ANTHROPIC_MODEL": "claude-model"},
         "https://api.anthropic.com/v1/messages", "X-api-key", "claude-key", True),
        ("anthropic", {"ANTHROPIC_API_KEY": "claude-key", "ANTHROPIC_MODEL": "claude-model"},
         "https://api.anthropic.com/v1/messages", "X-api-key", "claude-key", True),
        ("local", {"LOCAL_LLM_MODEL": "local-model"},
         "http://127.0.0.1:11434/v1/chat/completions", "Authorization", None, False),
    ],
)
def test_selected_provider_uses_its_protocol_and_credentials(
    monkeypatch, provider, variables, endpoint, auth_header, auth_value, anthropic
):
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_PROVIDER", provider)
    for name, value in variables.items():
        monkeypatch.setenv(name, value)
    requests = []
    answer = json.dumps(update(chart_type="bar"))

    def fake_urlopen(request, timeout):
        requests.append(request)
        if anthropic:
            response = {"content": [{"type": "text", "text": answer}]}
        else:
            response = {"choices": [{"message": {"content": answer}}]}
        return BytesIO(json.dumps(response).encode())

    monkeypatch.setattr("src.llm.client.urlopen", fake_urlopen)
    result = suggest_plan("Çubuk grafiğe çevir", COLUMNS, BASE_PLAN)
    assert approve(result, BASE_PLAN).plan == {**BASE_PLAN, "chart_type": "bar"}
    request = requests[0]
    body = json.loads(request.data)
    assert request.full_url == endpoint
    assert request.get_header(auth_header) == auth_value
    if anthropic:
        assert request.get_header("Anthropic-version") == "2023-06-01"
        assert body["max_tokens"] == 2048
        assert body["system"]
        assert body["messages"][0]["role"] == "user"
        assert "response_format" not in body
    else:
        assert body["response_format"] == {"type": "json_object"}
    if provider == "deepseek":
        assert body["model"] == "deepseek-flash"
        assert body["thinking"] == {"type": "disabled"}
    if provider == "local":
        assert request.get_header("X-api-key") is None


def test_provider_never_uses_another_providers_key(monkeypatch):
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_PROVIDER", "deepseek")
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated-key")
    result = suggest_plan("Sorgu", COLUMNS, BASE_PLAN)
    assert result.status == "unavailable"
    assert result.plan == BASE_PLAN


def test_deepseek_provider_is_loaded_from_dotenv(monkeypatch, tmp_path):
    (tmp_path / ".env").write_text(
        "LLM_ENABLED=true\nLLM_PROVIDER=deepseek\nDEEPSEEK_API_KEY=example-key\nDEEPSEEK_MODEL=custom-model\n",
        encoding="utf-8",
    )
    requests = []

    def fake_urlopen(request, timeout):
        requests.append(request)
        return BytesIO(json.dumps({"choices": [{"message": {"content": json.dumps(update(chart_type="bar"))}}]}).encode())

    monkeypatch.setattr("src.llm.client.urlopen", fake_urlopen)
    result = suggest_plan("Çubuk", COLUMNS, BASE_PLAN)
    assert approve(result, BASE_PLAN).status == "updated"
    assert requests[0].full_url == "https://api.deepseek.com/chat/completions"
    assert json.loads(requests[0].data)["model"] == "custom-model"


@pytest.mark.parametrize("endpoint", [
    "http://example.test/v1/chat/completions",
    "https://example.test/v1/chat/completions",
    "http://127.0.0.1.example.test/v1/chat/completions",
])
def test_local_provider_rejects_non_loopback_endpoints(monkeypatch, endpoint):
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_PROVIDER", "local")
    monkeypatch.setenv("LOCAL_LLM_MODEL", "local-model")
    monkeypatch.setenv("LOCAL_LLM_URL", endpoint)
    result = suggest_plan("Sorgu", COLUMNS, BASE_PLAN)
    assert result.status == "unavailable"
    assert result.plan == BASE_PLAN


def test_unknown_provider_preserves_plan(monkeypatch):
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_PROVIDER", "unknown")
    result = suggest_plan("Sorgu", COLUMNS, BASE_PLAN)
    assert result.status == "unavailable"
    assert result.plan == BASE_PLAN


def test_invalid_port_preserves_plan(monkeypatch):
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "example-key")
    monkeypatch.setenv("OPENAI_MODEL", "example-model")
    monkeypatch.setenv("OPENAI_CHAT_COMPLETIONS_URL", "https://example.test:notaport/completions")
    result = suggest_plan("Sorgu", COLUMNS, BASE_PLAN)
    assert result.status == "unavailable"
    assert result.plan == BASE_PLAN


def test_claude_invalid_response_preserves_plan(monkeypatch):
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "claude-key")
    monkeypatch.setenv("ANTHROPIC_MODEL", "claude-model")
    monkeypatch.setattr("src.llm.client.urlopen", lambda request, timeout: BytesIO(b'{"content": []}'))
    result = suggest_plan("Sorgu", COLUMNS, BASE_PLAN)
    assert result.status == "error"
    assert result.plan == BASE_PLAN
