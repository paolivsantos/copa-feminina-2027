import base64
import json
import re
from pathlib import Path
import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Copa Feminina 2027 — Painel Editorial", layout="wide")

BASE_DIR = Path(__file__).resolve().parent
HTML_CANDIDATES = [
    BASE_DIR / "historico" / "base_info_copa_feminina.html",
    BASE_DIR / "base_info_copa_feminina.html",
    BASE_DIR / "historico" / "base_info_copa_feminina",
    BASE_DIR / "base_info_copa_feminina",
]
JSON_PATH = BASE_DIR / "dados_copa_2027.json"

DEFAULT_META = {
    "torneio": "Copa do Mundo Feminina FIFA 2027",
    "sede": "Brasil",
    "periodo": "24/06/2027 a 25/07/2027",
    "ranking_ref": "07/12/2026",
    "ranking_proxima": "08/03/2027",
}

DEFAULT_REGRAS = {
    "grupos_texto": "8 grupos de 4 seleções (3 jogos por seleção; 2 melhores avançam).",
    "mata_mata_texto": "16 classificadas em jogo único; prorrogação (2x15 min) e pênaltis em caso de empate.",
    "elenco_texto": "23 jogadoras por seleção (3 goleiras); até 5 substituições em 3 paradas (+1 na prorrogação).",
    "desempate": [
        "Maior número de pontos",
        "Melhor saldo de gols",
        "Maior número de gols marcados",
        "Confronto direto",
        "Fair Play",
        "Sorteio da FIFA",
    ],
    "arbitragem": [
        "VAR e impedimento semiautomático com anúncio no estádio",
        "Substituição por concussão (1 troca adicional)",
        "Acréscimos rigorosos",
    ],
}

DEFAULT_CAMPEOES = [
    {"country": "Estados Unidos", "titles": 4, "years": "1991, 1999, 2015, 2019", "runnersUp": 1, "third": 3, "appearances": 9},
    {"country": "Alemanha", "titles": 2, "years": "2003, 2007", "runnersUp": 1, "third": 0, "appearances": 9},
    {"country": "Noruega", "titles": 1, "years": "1995", "runnersUp": 1, "third": 0, "appearances": 9},
    {"country": "Japão", "titles": 1, "years": "2011", "runnersUp": 1, "third": 0, "appearances": 9},
    {"country": "Espanha", "titles": 1, "years": "2023", "runnersUp": 0, "third": 0, "appearances": 3},
]

DEFAULT_EDICOES = [
    {"year": "1991", "host": "China", "champion": "Estados Unidos", "score": "2–1", "runnerUp": "Noruega"},
    {"year": "1995", "host": "Suécia", "champion": "Noruega", "score": "2–0", "runnerUp": "Alemanha"},
    {"year": "1999", "host": "EUA", "champion": "Estados Unidos", "score": "0–0 (5–4 pên.)", "runnerUp": "China"},
    {"year": "2003", "host": "EUA", "champion": "Alemanha", "score": "2–1 (g.o.)", "runnerUp": "Suécia"},
    {"year": "2007", "host": "China", "champion": "Alemanha", "score": "2–0", "runnerUp": "Brasil"},
    {"year": "2011", "host": "Alemanha", "champion": "Japão", "score": "2–2 (3–1 pên.)", "runnerUp": "Estados Unidos"},
    {"year": "2015", "host": "Canadá", "champion": "Estados Unidos", "score": "5–2", "runnerUp": "Japão"},
    {"year": "2019", "host": "França", "champion": "Estados Unidos", "score": "2–0", "runnerUp": "Holanda"},
    {"year": "2023", "host": "Austrália / N. Zelândia", "champion": "Espanha", "score": "1–0", "runnerUp": "Inglaterra"},
    {"year": "2027", "host": "Brasil", "champion": "Em disputa", "score": "24/06 – 25/07", "runnerUp": "10ª edição"},
]

DEFAULT_RANKING = [
    {"rank": 1, "team": "Espanha", "confed": "UEFA", "points": 2120.53, "diff": 0.0, "group": "Grupo C", "in2027": True},
    {"rank": 2, "team": "Inglaterra", "confed": "UEFA", "points": 2029.92, "diff": 5.0, "group": "Grupo B", "in2027": True},
    {"rank": 3, "team": "Alemanha", "confed": "UEFA", "points": 2025.08, "diff": -10.0, "group": "Grupo E", "in2027": True},
    {"rank": 4, "team": "Estados Unidos", "confed": "CONCACAF", "points": 2005.84, "diff": -36.0, "group": "Grupo H", "in2027": True},
    {"rank": 5, "team": "Japão", "confed": "AFC", "points": 1994.49, "diff": 0.0, "group": "Grupo G", "in2027": True},
    {"rank": 6, "team": "França", "confed": "UEFA", "points": 1982.70, "diff": -1.0, "group": "Grupo F", "in2027": True},
    {"rank": 7, "team": "Brasil", "confed": "CONMEBOL", "points": 1971.41, "diff": 0.0, "group": "Grupo A", "in2027": True},
]

PLAYER_COLS = ["num", "name", "pos", "club", "cups", "tone"]
CAMP_COLS = ["country", "titles", "years", "runnersUp", "third", "appearances"]
ED_COLS = ["year", "host", "champion", "score", "runnerUp"]
RANK_COLS = ["rank", "team", "confed", "points", "diff", "group", "in2027"]


def find_html() -> Path | None:
    return next((p for p in HTML_CANDIDATES if p.exists()), None)


def load_json_from_github_if_present() -> dict:
    token = st.secrets.get("GITHUB_TOKEN")
    repo = st.secrets.get("GITHUB_REPO")
    branch = st.secrets.get("GITHUB_BRANCH", "main")
    file_path = st.secrets.get("GITHUB_JSON_PATH", "dados_copa_2027.json")
    if token and repo:
        url = f"https://api.github.com/repos/{repo}/contents/{file_path}"
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
        resp = requests.get(url, headers=headers, params={"ref": branch}, timeout=10)
        if resp.status_code == 200:
            raw = base64.b64decode(resp.json()["content"]).decode("utf-8")
            return json.loads(raw)
    if JSON_PATH.exists():
        return json.loads(JSON_PATH.read_text(encoding="utf-8"))
    return {}


def save_json_local(data: dict) -> None:
    JSON_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def save_json_to_github(data: dict, commit_message: str) -> tuple[bool, str]:
    token = st.secrets.get("GITHUB_TOKEN")
    repo = st.secrets.get("GITHUB_REPO")
    branch = st.secrets.get("GITHUB_BRANCH", "main")
    file_path = st.secrets.get("GITHUB_JSON_PATH", "dados_copa_2027.json")

    if not token or not repo:
        return False, "GITHUB_TOKEN ou GITHUB_REPO não configurados nos Secrets."

    url = f"https://api.github.com/repos/{repo}/contents/{file_path}"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}

    sha = None
    get_resp = requests.get(url, headers=headers, params={"ref": branch}, timeout=15)
    if get_resp.status_code == 200:
        sha = get_resp.json().get("sha")
    elif get_resp.status_code != 404:
        return False, f"Erro ao ler arquivo ({get_resp.status_code}): {get_resp.text}"

    content_b64 = base64.b64encode(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")).decode("utf-8")
    payload = {"message": commit_message, "content": content_b64, "branch": branch}
    if sha:
        payload["sha"] = sha

    put_resp = requests.put(url, headers=headers, json=payload, timeout=15)
    if put_resp.status_code in (200, 201):
        return True, "Salvo diretamente no GitHub!"
    return False, f"Erro ao salvar ({put_resp.status_code}): {put_resp.text}"


def persist_data(data: dict, commit_msg: str) -> None:
    st.session_state["dados_copa"] = data
    save_json_local(data)
    ok, msg = save_json_to_github(data, commit_msg)
    if ok:
        st.success(msg)
    else:
        st.error(msg)


def to_df(rows: list | None, cols: list[str]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(columns=cols)
    df = pd.DataFrame(rows)
    for c in cols:
        if c not in df.columns:
            df[c] = None
    return df[cols]


if "dados_copa" not in st.session_state:
    loaded = load_json_from_github_if_present()
    loaded.setdefault("meta", dict(DEFAULT_META))
    loaded.setdefault("regras", dict(DEFAULT_REGRAS))
    loaded.setdefault("campeoes", list(DEFAULT_CAMPEOES))
    loaded.setdefault("edicoes", list(DEFAULT_EDICOES))
    loaded.setdefault("fifa_ranking", list(DEFAULT_RANKING))
    loaded.setdefault("grupos", [])
    loaded.setdefault("sedes", [])
    st.session_state["dados_copa"] = loaded

dados = st.session_state["dados_copa"]
html_path = find_html()
html_text = html_path.read_text(encoding="utf-8") if html_path else ""

st.title("Copa do Mundo Feminina 2027 — Painel Editorial")
st.caption("Edição persistida em dados_copa_2027.json via GitHub API • Snapshot original preservado.")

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

# 1. BRASIL NA COPA
with tab_brasil:
    st.subheader("Brasil na Copa")
    cenario = dados.get("brasil_cenario", {
        "primeiro_lugar": "Enfrenta o 2º do Grupo B em 11/07/2027 (17:00), no Maracanã.",
        "segundo_lugar": "Enfrenta o 1º do Grupo B em 11/07/2027 (21:00), na Arena Castelão.",
    })
    c1, c2 = st.columns(2)
    p1 = c1.text_area("Cenário 1º do Grupo A", value=cenario.get("primeiro_lugar", ""), key="br_p1")
    p2 = c2.text_area("Cenário 2º do Grupo A", value=cenario.get("segundo_lugar", ""), key="br_p2")
    if st.button("Salvar cenário do Brasil", type="primary", key="btn_brasil"):
        dados["brasil_cenario"] = {"primeiro_lugar": p1, "segundo_lugar": p2}
        persist_data(dados, "Atualiza cenário do Brasil")

# 2. SEDES & JOGOS
with tab_sedes:
    st.subheader("Sedes & Jogos")
    sedes = dados.get("sedes", [])
    if not sedes:
        st.info("Nenhuma sede carregada em `sedes` no JSON. Você pode adicionar abaixo ou importar o JSON completo.")
        sedes_df = st.data_editor(
            pd.DataFrame(columns=["id", "city", "uf", "stadium", "capacity", "totalMatches"]),
            num_rows="dynamic",
            width="stretch",
            key="editor_sedes_vazio",
        )
        if st.button("Salvar sedes no GitHub", type="primary", key="btn_sedes_vazio"):
            dados["sedes"] = sedes_df.to_dict(orient="records")
            persist_data(dados, "Inicializa sedes da Copa 2027")
    else:
        idx_sede = st.selectbox(
            "Cidade-sede",
            range(len(sedes)),
            format_func=lambda i: f"{sedes[i].get('city', '')} ({sedes[i].get('uf', '')})",
            key="sel_sede",
        )
        sede = sedes[idx_sede]
        jogos = sede.get("matches", [])
        rows = [
            {
                "date": m.get("date", ""),
                "time": m.get("time", ""),
                "stage": m.get("stage", ""),
                "sides_str": " | ".join(m.get("sides", [])) if isinstance(m.get("sides"), list) else str(m.get("sides", "")),
                "status": m.get("status", "A definir"),
            }
            for m in jogos
        ]
        m_df = to_df(rows, ["date", "time", "stage", "sides_str", "status"])
        edited_m = st.data_editor(m_df, num_rows="dynamic", width="stretch", key=f"ed_sede_{idx_sede}")
        if st.button("Salvar jogos desta sede", type="primary", key=f"btn_sede_{idx_sede}"):
            novos = []
            for _, r in edited_m.iterrows():
                sides = [x.strip() for x in str(r.get("sides_str", "")).split("|") if x.strip()]
                novos.append({
                    "date": r.get("date", ""),
                    "time": r.get("time", ""),
                    "stage": r.get("stage", ""),
                    "sides": sides,
                    "status": r.get("status", "A definir"),
                })
            dados["sedes"][idx_sede]["matches"] = novos
            persist_data(dados, f"Atualiza jogos: {sede.get('city', '')}")

# 3. SELEÇÕES & ELENCOS
with tab_selecoes:
    st.subheader("Seleções & Elencos")
    grupos = dados.get("grupos", [])
    if not grupos:
        st.warning("O array `grupos` ainda não está presente no `dados_copa_2027.json`.")
        if st.button("Criar estrutura inicial de grupos (A–H)", key="btn_init_grupos"):
            dados["grupos"] = [{"id": ch, "label": f"Grupo {ch}", "teams": []} for ch in "ABCDEFGH"]
            persist_data(dados, "Cria estrutura inicial dos grupos A-H")
    else:
        col_g, col_t = st.columns(2)
        g_idx = col_g.selectbox("Grupo", range(len(grupos)), format_func=lambda i: grupos[i]["label"], key="sel_grp")
        teams = grupos[g_idx].get("teams", [])
        if not teams:
            st.info("Nenhuma seleção cadastrada neste grupo ainda.")
        else:
            t_idx = col_t.selectbox(
                "Seleção",
                range(len(teams)),
                format_func=lambda i: f"{teams[i].get('name', '')} ({teams[i].get('code', '')})",
                key="sel_team",
            )
            team = teams[t_idx]
            c1, c2, c3, c4 = st.columns(4)
            coach = c1.text_input("Técnico(a)", value=team.get("coach", ""), key=f"coach_{g_idx}_{t_idx}")
            ranking = c2.text_input("Ranking FIFA", value=team.get("ranking", ""), key=f"rank_{g_idx}_{t_idx}")
            appearances = c3.text_input("Participações", value=team.get("appearances", ""), key=f"app_{g_idx}_{t_idx}")
            best_result = c4.text_input("Melhor resultado", value=team.get("bestResult", ""), key=f"best_{g_idx}_{t_idx}")

            players_df = to_df(team.get("players", []), PLAYER_COLS)
            edited_players = st.data_editor(
                players_df,
                num_rows="dynamic",
                width="stretch",
                key=f"ed_players_{g_idx}_{t_idx}",
            )
            if st.button("Salvar seleção no GitHub", type="primary", key=f"btn_team_{g_idx}_{t_idx}"):
                team["coach"] = coach
                team["ranking"] = ranking
                team["appearances"] = appearances
                team["bestResult"] = best_result
                team["players"] = edited_players.dropna(how="all").to_dict(orient="records")
                dados["grupos"][g_idx]["teams"][t_idx] = team
                persist_data(dados, f"Atualiza seleção: {team.get('name', '')}")

# 4. REGRAS & FORMATO
with tab_regras:
    st.subheader("Regras & Formato")
    regras = dados.get("regras", dict(DEFAULT_REGRAS))
    g_txt = st.text_area("Fase 1 • Grupos", value=regras.get("grupos_texto", ""), key="rg_grp")
    m_txt = st.text_area("Fase 2 • Mata-Mata", value=regras.get("mata_mata_texto", ""), key="rg_mat")
    e_txt = st.text_area("Elencos & Substituições", value=regras.get("elenco_texto", ""), key="rg_el")
    desempate_txt = st.text_area(
        "Critérios de desempate (1 por linha)",
        value="\n".join(regras.get("desempate", [])),
        key="rg_des",
    )
    arb_txt = st.text_area(
        "Tecnologia & Arbitragem (1 por linha)",
        value="\n".join(regras.get("arbitragem", [])),
        key="rg_arb",
    )
    if st.button("Salvar regras no GitHub", type="primary", key="btn_regras"):
        dados["regras"] = {
            "grupos_texto": g_txt,
            "mata_mata_texto": m_txt,
            "elenco_texto": e_txt,
            "desempate": [x.strip() for x in desempate_txt.splitlines() if x.strip()],
            "arbitragem": [x.strip() for x in arb_txt.splitlines() if x.strip()],
        }
        persist_data(dados, "Atualiza regras e formato")

# 5. QUADRO DE CAMPEÃS
with tab_campeas:
    st.subheader("Quadro de Campeãs")
    camp_df = to_df(dados.get("campeoes"), CAMP_COLS)
    edited_camp = st.data_editor(camp_df, num_rows="dynamic", width="stretch", key="ed_campeoes")

    st.markdown("#### Finais / Edições")
    ed_df = to_df(dados.get("edicoes"), ED_COLS)
    edited_ed = st.data_editor(ed_df, num_rows="dynamic", width="stretch", key="ed_edicoes")

    if st.button("Salvar quadro de campeãs", type="primary", key="btn_campeas"):
        dados["campeoes"] = edited_camp.dropna(how="all").to_dict(orient="records")
        dados["edicoes"] = edited_ed.dropna(how="all").to_dict(orient="records")
        persist_data(dados, "Atualiza quadro de campeãs e edições")

# 6. RANKING FIFA
with tab_ranking:
    st.subheader("Ranking FIFA")
    meta = dados.get("meta", dict(DEFAULT_META))
    c1, c2 = st.columns(2)
    ref_date = c1.text_input("Data de referência", value=meta.get("ranking_ref", "07/12/2026"), key="rk_ref")
    next_date = c2.text_input("Próxima atualização", value=meta.get("ranking_proxima", "08/03/2027"), key="rk_next")

    rank_df = to_df(dados.get("fifa_ranking"), RANK_COLS)
    edited_rank = st.data_editor(rank_df, num_rows="dynamic", width="stretch", key="ed_ranking")

    if st.button("Salvar Ranking FIFA", type="primary", key="btn_ranking"):
        dados["meta"]["ranking_ref"] = ref_date
        dados["meta"]["ranking_proxima"] = next_date
        dados["fifa_ranking"] = edited_rank.dropna(how="all").to_dict(orient="records")
        persist_data(dados, f"Atualiza Ranking FIFA ({ref_date})")

# 7. PREVIEW & JSON
with tab_historico:
    st.subheader("Preview do HTML & JSON")
    if html_path:
        st.caption(f"Snapshot carregado: `{html_path.relative_to(BASE_DIR)}`")
        altura = st.slider("Altura do preview (px)", 600, 1400, 920, 40, key="sl_altura")
        components.html(html_text, height=altura, scrolling=True)
    else:
        st.warning("Arquivo base_info_copa_feminina.html não encontrado.")
    st.download_button(
        "Baixar dados_copa_2027.json",
        data=json.dumps(dados, ensure_ascii=False, indent=2),
        file_name="dados_copa_2027.json",
        mime="application/json",
    )
    with st.expander("Inspecionar dados_copa_2027.json"):
        st.json(dados)
