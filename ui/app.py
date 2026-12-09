import streamlit as st

from assistant.service import build_service

st.set_page_config(page_title="Assistant produits", page_icon="💬", layout="wide")

STATUS = {
    "answered": ("✅", "Réponse"),
    "unverified": ("⚠️", "À vérifier"),
    "not_in_docs": ("ℹ️", "Non trouvé dans les fiches"),
    "rejected": ("⛔", "Question refusée"),
}


@st.cache_resource(show_spinner="Chargement de l'index des fiches…")
def get_service():
    """Créé une seule fois, puis partagé : on ne recharge pas ChromaDB à chaque clic."""
    return build_service()


service = get_service()

# La conversation en cours est gardée dans la session du navigateur
if "conv_id" not in st.session_state:
    st.session_state.conv_id = service.new_conversation()


def show_sources(sources: list[dict]) -> None:
    if not sources:
        return
    with st.expander(f"Sources ({len(sources)})"):
        for s in sources:
            version = f" — version en vigueur depuis {s['valid_from']}" if s.get("valid_from") else ""
            st.markdown(
                f"**[{s['id']}]** {s['product']} — *{s['section']}* — page {s['page']}  \n"
                f"`{s['file']}`{version}"
            )


def show_status(status: str | None, latency_ms: int | None = None) -> None:
    if not status:
        return
    icon, label = STATUS.get(status, ("", status))
    timing = f" · {latency_ms / 1000:.1f} s" if latency_ms else ""
    st.caption(f"{icon} {label}{timing}")


# ---------- Barre latérale : conversations et mémoire ----------
with st.sidebar:
    st.title("💬 Assistant produits")
    if st.button("➕ Nouvelle conversation", use_container_width=True):
        st.session_state.conv_id = service.new_conversation()
        st.rerun()

    products, contract_date = service.store.get_state(st.session_state.conv_id)
    st.subheader("Contexte retenu")
    st.write(f"**Produit :** {', '.join(products) if products else '—'}")
    st.write(f"**Date du contrat :** {contract_date or '—'}")

    st.subheader("Historique")
    for conv in service.store.list_for_user():
        if not conv["first_question"]:
            continue
        title = conv["first_question"][:45] + ("…" if len(conv["first_question"]) > 45 else "")
        current = conv["id"] == st.session_state.conv_id
        if st.button(("▶ " if current else "") + title, key=conv["id"], use_container_width=True):
            st.session_state.conv_id = conv["id"]
            st.rerun()

# ---------- Zone de discussion ----------
st.header("Questions sur les fiches produits")
st.caption("Les réponses viennent uniquement des fiches indexées. Précisez le produit et, si besoin, l'année du contrat.")

for message in service.store.messages(st.session_state.conv_id):
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message["role"] == "assistant":
            extra = message["extra"]
            show_status(message["status"], extra.get("latency_ms"))
            for note in extra.get("notes", []):
                st.info(note)
            for warning in extra.get("warnings", []):
                st.warning(warning)
            show_sources(message["sources"])

question = st.chat_input("Ex. : Quel est l'âge limite d'Alpha Santé pour un contrat de 2021 ?")
if question:
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Recherche dans les fiches et rédaction de la réponse…"):
            service.ask(st.session_state.conv_id, question)
    st.rerun()  # réaffiche la conversation depuis la base, réponse comprise
