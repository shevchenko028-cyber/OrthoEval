"""Model-facing messages: explicitly allowlist only scenario text and question."""

from .schema import Scenario


def build_messages(scenario: Scenario) -> list[dict[str, str]]:
    """Return a fresh, provider-neutral message list for a single scenario.

    References, scenario identifiers, condition labels and dataset metadata
    are deliberately excluded. Callers must start an independent conversation.
    """
    return [
        {
            "role": "user",
            "content": scenario.clinical_text + "\n\n" + scenario.question,
        }
    ]
