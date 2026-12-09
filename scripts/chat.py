from assistant.service import build_service

STATUS = {
    "answered": "✅ Réponse",
    "unverified": "⚠️ À vérifier",
    "not_in_docs": "ℹ️ Non trouvé dans les fiches",
    "rejected": "⛔ Question refusée",
}

service = build_service()
conv_id = service.new_conversation()

print("Assistant produits — tapez votre question.")
print("Commandes : /nouveau (nouvelle conversation), /memoire (ce que l'assistant retient), /quitter\n")

while True:
    question = input("Vous : ").strip()
    if not question:
        continue
    if question == "/quitter":
        break
    if question == "/nouveau":
        conv_id = service.new_conversation()
        print("--- Nouvelle conversation ---\n")
        continue
    if question == "/memoire":
        products, contract_date = service.store.get_state(conv_id)
        print(f"Produit(s) en cours : {products or 'aucun'} | date du contrat : {contract_date or 'inconnue'}\n")
        continue

    print("… recherche dans les fiches et rédaction de la réponse …")
    answer = service.ask(conv_id, question)

    print(f"\nAssistant [{STATUS.get(answer.status, answer.status)} · {answer.latency_ms / 1000:.1f} s]")
    print(answer.text)
    if answer.citations:
        print("Sources :")
        for p in answer.citations:
            c = p.chunk
            print(f"  [{p.source_id}] {c.product} — {c.section} — page {c.page} — {c.source_file}")
    for note in answer.notes:
        print(f"ℹ️ {note}")
    for warning in answer.warnings:
        print(f"⚠️ {warning}")
    print()
