"""Client per i modelli su OpenRouter (API compatibile OpenAI)."""

from typing import Protocol

from openai import OpenAI

from app import config


class ChatModel(Protocol):
    """Qualsiasi oggetto con questo metodo può fare da "cervello" dell'assistente."""

    name: str

    def complete(self, messages: list[dict]) -> str: ...


class OpenRouterModel:
    def __init__(
        self,
        model: str = config.TARGET_MODEL,
        provider: dict | None = None,
        temperature: float = config.TARGET_TEMPERATURE,
        max_tokens: int = 700,
    ):
        if not config.OPENROUTER_API_KEY:
            raise RuntimeError(
                "OPENROUTER_API_KEY mancante: copia .env.example in .env e inserisci la chiave."
            )
        self.name = model
        self.provider = provider if provider is not None else config.TARGET_PROVIDER
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.client = OpenAI(base_url=config.OPENROUTER_BASE_URL, api_key=config.OPENROUTER_API_KEY)
        self.last_usage = None
        self.total_cost = 0.0  # dollari, come riportati da OpenRouter
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0

    def complete(self, messages: list[dict]) -> str:
        resp = self.client.chat.completions.create(
            model=self.name,
            messages=messages,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            # Routing di OpenRouter: provider fissato, niente fallback su altri provider.
            extra_body={"provider": self.provider, "usage": {"include": True}},
        )
        self.last_usage = resp.usage
        if resp.usage:
            self.total_cost += float(getattr(resp.usage, "cost", 0) or 0)
            self.total_prompt_tokens += resp.usage.prompt_tokens or 0
            self.total_completion_tokens += resp.usage.completion_tokens or 0
        return resp.choices[0].message.content or ""
