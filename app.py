import json
import re
from pathlib import Path
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Copa Feminina 2027 — Painel", layout="wide")

BASE_DIR = Path(__file__).resolve().parent
HTML_CANDIDATES = [
    BASE_DIR / "historico" / "base_info_copa_feminina.html",
    BASE_DIR / "base_info_copa_feminina.html",
    BASE_DIR / "historico" / "base_info_copa_feminina",
    BASE_DIR / "base_info_copa_feminina",
]
JSON_PATH = BASE_DIR / "dados_copa_2027.json"


def load_json() -> dict:
    if JSON_PATH.exists():
        return json.loads(JSON_PATH.read_text(encoding="utf-8"))
    return {}


def save_json(data: dict) -> None:
    JSON_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def find_html() -> Path | None:
    return next((p for p in HTML_CANDIDATES if p.exists()), None)


def extract_groups_from_html(html_text: str) -> list:
    """Extrai o array const GROUPS = [...] do HTML original para inicializar o editor."""
    match = re.search(r"const\s+GROUPS\s*=\s*(\[.*?\]);\s*const\s+CHAMPIONS", html_text, re.S)
    if not match:
        return []
    raw = match.group(1)
    # Converte sintaxe JS simples (chaves sem aspas e aspas simples) para JSON válido
    raw = re.sub(r"//.*", "", raw)
    raw = re.sub(r"([{,]\s*)([a-zA-Z_][a-zA-Z0-9_]*)\s*:", r'\1"\2":', raw)
    raw = raw.replace("'", '"')
    raw = re.sub(r",\s*([}\]])", r"\1", raw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return []


dados = load_json()
html_path = find_html()

# Garante que 'grupos' exista na sessão/JSON a partir do HTML histórico
if "grupos" not in dados and html_path:
    grupos_extraidos = extract_groups_from_html(html_path.read_text(encoding="utf-8"))
    if grupos_extraidos:
        dados["grupos"] = grupos_extraidos

st.title("Copa do Mundo Feminina 2027 — Painel Editorial")
st.caption("Seções organizadas por aba do infográfico • Histórico preservado em base_info_copa_feminina.html")

(
    tab_brasil,
    tab_sedes,
    tab_selecoes,
    tab_regras,
    tab_campeas,
    tab_ranking,
    tab_historico,
) = st.tabs([
    "Brasil na Copa",
    "Sedes & Jogos",
    "Seleções & Elencos",
    "Regras & Formato",
    "Quadro de Campeãs",
    "Ranking FIFA",
    "Preview & JSON",
])

with tab_brasil:
    st.subheader("Brasil na Copa")
    st.info("Em breve: gestão dos jogos da Seleção, destaques e cenário de classificação no mata-mata.")

with tab_sedes:
    st.subheader("Sedes & Jogos")
    st.info("Em breve: edição de estádios, datas, horários e status dos 64 jogos.")

with tab_selecoes:
    st.subheader("Seleções & Elencos")
    grupos = dados.get("grupos", [])

    if not grupos:
        st.warning("Não foi possível carregar os grupos do JSON nem do HTML histórico.")
    else:
        col_g, col_t = st.columns(2)
        with col_g:
            grupo_opcoes = {f"{g['label']}": idx for idx, g in enumerate(grupos)}
            grupo_sel = st.selectbox("Grupo", list(grupo_opcoes.keys()))
            g_idx = grupo_opcoes[grupo_sel]
            grupo = grupos[g_idx]

        with col_t:
            time_opcoes = {f"{t['name']} ({t['code']})": idx for idx, t in enumerate(grupo["teams"])}
            time_sel = st.selectbox("Seleção", list(time_opcoes.keys()))
            t_idx = time_opcoes[time_sel]
            team = grupo["teams"][t_idx]

        st.markdown("#### Dados da Seleção")
        c1, c2, c3, c4 = st.columns(4)
        coach = c1.text_input("Técnico(a)", value=team.get("coach", ""), key=f"coach_{team['id']}")
        ranking = c2.text_input("Ranking FIFA", value=team.get("ranking", ""), key=f"rank_{team['id']}")
        appearances = c3.text_input("Participações", value=team.get("appearances", ""), key=f"app_{team['id']}")
        best_result = c4.text_input("Melhor resultado", value=team.get("bestResult", ""), key=f"best_{team['id']}")

        st.markdown("#### Elenco (adicione, edite ou remova linhas)")
        players_df = pd.DataFrame(team.get("players", []))
        edited_df = st.data_editor(
            players_df,
            num_rows="dynamic",
            use_container_width=True,
            key=f"editor_{team['id']}",
            column_config={
                "num": st.column_config.NumberColumn("Nº", min_value=1, max_value=99, step=1),
                "name": st.column_config.TextColumn("Nome"),
                "pos": st.column_config.SelectboxColumn("Posição", options=["GOL", "ZAG", "LAT", "MEI", "ATA"]),
                "club": st.column_config.TextColumn("Clube"),
                "cups": st.column_config.TextColumn("Experiência"),
                "tone": st.column_config.TextColumn("Cor (hex)"),
            },
        )

        col_btn1, col_btn2 = st.columns([1, 2])
        with col_btn1:
            if st.button("Salvar alterações desta seleção", type="primary"):
                team["coach"] = coach
                team["ranking"] = ranking
                team["appearances"] = appearances
                team["bestResult"] = best_result
                team["players"] = edited_df.dropna(subset=["name"]).to_dict(orient="records")
                dados["grupos"][g_idx]["teams"][t_idx] = team
                save_json(dados)
                st.success(f"{team['name']} atualizado no dados_copa_2027.json (sessão atual)!")

        with col_btn2:
            st.download_button(
                "Baixar dados_copa_2027.json atualizado",
                data=json.dumps(dados, ensure_ascii=False, indent=2),
                file_name="dados_copa_2027.json",
                mime="application/json",
            )

with tab_regras:
    st.subheader("Regras & Formato")
    st.info("Em breve: edição dos blocos de formato, critérios de desempate e arbitragem.")

with tab_campeas:
    st.subheader("Quadro de Campeãs")
    st.info("Em breve: edição do ranking histórico de títulos e finais.")

with tab_ranking:
    st.subheader("Ranking FIFA")
    st.info("Em breve: atualização de pontos, posições e variação por data de corte.")

with tab_historico:
    st.subheader("Preview do HTML & JSON")
    if html_path:
        st.caption(f"Snapshot carregado: `{html_path.relative_to(BASE_DIR)}`")
        altura = st.slider("Altura do preview (px)", min_value=600, max_value=1400, value=920, step=40)
        components.html(html_path.read_text(encoding="utf-8"), height=altura, scrolling=True)
    else:
        st.warning("Arquivo base_info_copa_feminina.html não encontrado.")
    with st.expander("Inspecionar dados_copa_2027.json"):
        st.json(dados)
