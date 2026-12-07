from types import SimpleNamespace

from manimation_agent import gen
from manimation_agent.system_prompt import PLAN_PROMPT, STORYBOARD_REPAIR_PROMPT, SYSTEM_PROMPT


def test_generate_plan_uses_planning_prompt(monkeypatch):
    requests = []
    client_options = []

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
            "api_key": gen.API_KEY,
            "base_url": gen.BASE_URL,
            "timeout": gen.LLM_TIMEOUT_SECONDS,
            "max_retries": 2,
        }
    ]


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
