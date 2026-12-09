
from assistant.llm.client import OllamaLLM


llm = OllamaLLM()

response = llm.generate(
    prompt="Réponds uniquement par : Connexion réussie."
)

print("Réponse du modèle :")
print(response)
