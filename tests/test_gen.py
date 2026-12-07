from types import SimpleNamespace

from manimation_agent import gen
from manimation_agent.system_prompt import PLAN_PROMPT, SYSTEM_PROMPT


def test_generate_plan_uses_planning_prompt(monkeypatch):
    requests = []

    class FakeClient:
        def __init__(self, **kwargs):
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
