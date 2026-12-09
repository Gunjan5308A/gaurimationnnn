from types import SimpleNamespace

import config
import pytest
from manimation_agent import gen
from manimation_agent.system_prompt import PLAN_PROMPT, STORYBOARD_REPAIR_PROMPT, SYSTEM_PROMPT


def test_generate_plan_uses_planning_prompt(monkeypatch):
    requests = []
    client_options = []
    provider = config.LLMProvider("A", "test-key", "https://example.test/v1", "test-model")
    monkeypatch.setattr(gen, "get_llm_providers", lambda: (provider,))
    monkeypatch.setattr(gen, "_provider_index", 0)

    class FakeClient:
        def __init__(self, **kwargs):
            client_options.append(kwargs)
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **request: requests.append(request)
                    or SimpleNamespace(
                        choices=[SimpleNamespace(message=SimpleNamespace(content="  Plan text  "))]
                    )
                )
            )

    monkeypatch.setattr(gen, "OpenAI", FakeClient)
    assert gen.generate_plan("Explain parallelogram area") == "Plan text"
    assert requests[0]["messages"] == [
        {"role": "system", "content": PLAN_PROMPT},
        {"role": "user", "content": "Explain parallelogram area"},
    ]
    assert client_options == [
        {
            "api_key": "test-key",
            "base_url": "https://example.test/v1",
            "timeout": gen.LLM_TIMEOUT_SECONDS,
            "max_retries": 0,
        }
    ]
    assert requests[0]["model"] == "test-model"


def test_generate_rotates_between_providers(monkeypatch):
    providers = (
        config.LLMProvider("A", "key-a", "https://a.test/v1", "model-a"),
        config.LLMProvider("B", "key-b", "https://b.test/v1", "model-b"),
    )
    client_options = []
    requests = []
    monkeypatch.setattr(gen, "get_llm_providers", lambda: providers)
    monkeypatch.setattr(gen, "_provider_index", 0)

    class FakeClient:
        def __init__(self, **kwargs):
            client_options.append(kwargs)
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **request: requests.append(request)
                    or SimpleNamespace(choices=[])
                )
            )

    monkeypatch.setattr(gen, "OpenAI", FakeClient)
    gen._generate("system", "first")
    gen._generate("system", "second")

    assert [options["api_key"] for options in client_options] == ["key-a", "key-b"]
    assert [request["model"] for request in requests] == ["model-a", "model-b"]


def test_generate_fails_over_on_rate_limit(monkeypatch):
    class FakeRateLimitError(Exception):
        pass

    providers = (
        config.LLMProvider("A", "key-a", "https://a.test/v1", "model-a"),
        config.LLMProvider("B", "key-b", "https://b.test/v1", "model-b"),
    )
    attempted_keys = []
    attempted_models = []
    monkeypatch.setattr(gen, "RateLimitError", FakeRateLimitError)
    monkeypatch.setattr(gen, "get_llm_providers", lambda: providers)
    monkeypatch.setattr(gen, "_provider_index", 0)

    class FakeClient:
        def __init__(self, api_key, **kwargs):
            self.api_key = api_key
            self.options = kwargs
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        def create(self, **kwargs):
            attempted_keys.append(self.api_key)
            attempted_models.append(kwargs["model"])
            if self.api_key == "key-a":
                raise FakeRateLimitError("rate limited")
            return SimpleNamespace(choices=[])

    monkeypatch.setattr(gen, "OpenAI", FakeClient)

    assert gen._generate("system", "prompt").choices == []
    assert attempted_keys == ["key-a", "key-b"]
    assert attempted_models == ["model-a", "model-b"]


def test_provider_configuration_reads_both_configs(monkeypatch):
    for key in (
        "API_KEY_A", "BASE_URL_A", "MODEL_A",
        "API_KEY_B", "BASE_URL_B", "MODEL_B",
        "API_KEY", "OPENAI_API_KEY", "BASE_URL", "MODEL",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("API_KEY_A", "key-a")
    monkeypatch.setenv("BASE_URL_A", "https://a.test/v1")
    monkeypatch.setenv("MODEL_A", "model-a")
    monkeypatch.setenv("API_KEY_B", "key-b")
    monkeypatch.setenv("BASE_URL_B", "https://b.test/v1")
    monkeypatch.setenv("MODEL_B", "model-b")

    assert config.get_llm_providers() == (
        config.LLMProvider("A", "key-a", "https://a.test/v1", "model-a"),
        config.LLMProvider("B", "key-b", "https://b.test/v1", "model-b"),
    )


def test_provider_configuration_uses_legacy_settings_as_provider_a(monkeypatch):
    for key in ("API_KEY_A", "BASE_URL_A", "MODEL_A", "API_KEY_B", "BASE_URL_B", "MODEL_B"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("API_KEY", "legacy-key")
    monkeypatch.setenv("BASE_URL", "https://legacy.test/v1")
    monkeypatch.setenv("MODEL", "legacy-model")

    assert config.get_llm_providers() == (
        config.LLMProvider("A", "legacy-key", "https://legacy.test/v1", "legacy-model"),
    )


def test_provider_configuration_rejects_partial_provider(monkeypatch):
    for key in (
        "API_KEY_A", "BASE_URL_A", "MODEL_A",
        "API_KEY_B", "BASE_URL_B", "MODEL_B",
        "API_KEY", "OPENAI_API_KEY", "BASE_URL", "MODEL",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("API_KEY_A", "key-a")

    with pytest.raises(ValueError) as error:
        config.get_llm_providers()
    assert "BASE_URL_A" in str(error.value)
    assert "MODEL_A" in str(error.value)


def test_generate_plan_retries_empty_responses(monkeypatch):
    responses = iter(
        [
            SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="  "))]),
            SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="Plan"))]),
        ]
    )
    monkeypatch.setattr(gen, "_generate", lambda *args: next(responses))

    assert gen.generate_plan("topic") == "Plan"


def test_generate_storyboard_sends_plan_to_storyboard_prompt(monkeypatch):
    requests = []
    response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content='{"title":"Area","scenes":[]}'))]
    )

    def fake_generate(plan):
        requests.append(plan)
        return response

    monkeypatch.setattr(gen, "generate", fake_generate)

    assert gen.generate_storyboard("A title followed by the proof") == {"title": "Area", "scenes": []}
    assert requests == ["A title followed by the proof"]


def test_generate_storyboard_response_uses_dedicated_repair_prompt(monkeypatch):
    requests = []
    response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content='{"title":"fixed"}'))]
    )
    monkeypatch.setattr(
        gen,
        "_generate",
        lambda system_prompt, user: requests.append((system_prompt, user)) or response,
    )

    result = gen.generate_storyboard_response(
        "Repair this malformed storyboard.", repair=True
    )

    assert result == '{"title":"fixed"}'
    assert requests == [
        (STORYBOARD_REPAIR_PROMPT, "Repair this malformed storyboard.")
    ]


def test_scrape_json_from_tool_wrapper_and_rejects_invalid_json():
    response = '<tool_call>{"name":"generate","arguments":{"title":"Area","scenes":[]}}</tool_call>'

    assert gen.scrape_json_from_response(response) == {
        "name": "generate",
        "arguments": {"title": "Area", "scenes": []},
    }
    assert gen.scrape_json_from_response("not json {broken") is None
