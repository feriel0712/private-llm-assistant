
import ollama

from assistant.config import get_settings


class OllamaLLM:
    """Client pour communiquer avec le modèle local via Ollama."""

    def __init__(self):
        self.settings = get_settings()

        self.client = ollama.Client(
            host=self.settings.ollama_base_url,
            timeout=self.settings.llm_timeout_s,
        )

    def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        """Génère une réponse à partir d'un prompt."""

        messages = []

        if system_prompt:
            messages.append({
                "role": "system",
                "content": system_prompt,
            })

        messages.append({
            "role": "user",
            "content": prompt,
        })

        response = self.client.chat(
            model=self.settings.llm_model,
            messages=messages,
            options={
                "temperature": self.settings.llm_temperature,
                "num_ctx": self.settings.llm_num_ctx,
            },
        )

        return response.message.content
