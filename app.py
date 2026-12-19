import json
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Copa Feminina 2027 — Histórico", layout="wide")

BASE_DIR = Path(__file__).resolve().parent
HTML_CANDIDATES = [
    BASE_DIR / "historico" / "base_info_copa_feminina.html",
    BASE_DIR / "base_info_copa_feminina.html",
    BASE_DIR / "historico" / "base_info_copa_feminina",
    BASE_DIR / "base_info_copa_feminina",
    BASE_DIR / "historico" / "teste_info_copa_v2_2.html",
    BASE_DIR / "teste_info_copa_v2_2.html",
]
JSON_PATH = BASE_DIR / "dados_copa_2027.json"

st.title("Copa do Mundo Feminina 2027 — Base & Histórico")
st.caption("Etapa 1: preservação do snapshot HTML e base JSON (sem atualização dinâmica ainda).")

dados = None
if JSON_PATH.exists():
    dados = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    meta = dados.get("meta", {})
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Seleções", meta.get("selecoes", 32))
    c2.metric("Sedes", meta.get("sedes", 8))
    c3.metric("Jogos", meta.get("jogos", 64))
    c4.metric("Ranking ref.", meta.get("ranking_ref", "—"))

aba_html, aba_json = st.tabs(["Preview do HTML (Histórico)", "JSON Estruturado"])

with aba_html:
    html_path = next((p for p in HTML_CANDIDATES if p.exists()), None)
    if html_path:
        st.caption(f"Arquivo carregado: `{html_path.relative_to(BASE_DIR)}`")
        altura = st.slider("Altura do preview (px)", min_value=600, max_value=1400, value=920, step=40)
        html_code = html_path.read_text(encoding="utf-8")
        components.html(html_code, height=altura, scrolling=True)
    else:
        st.warning("Arquivo base_info_copa_feminina.html ainda não encontrado no repositório.")
        arquivos_html = [str(p.relative_to(BASE_DIR)) for p in BASE_DIR.rglob("*.html")]
        st.write("Arquivos `.html` encontrados:", arquivos_html or "Nenhum")

with aba_json:
    if dados:
        st.download_button(
            "Baixar dados_copa_2027.json",
            data=json.dumps(dados, ensure_ascii=False, indent=2),
            file_name="dados_copa_2027.json",
            mime="application/json",
        )
        st.json(dados)
    else:
        st.info("Crie o arquivo dados_copa_2027.json na raiz para inspecionar o histórico.")
