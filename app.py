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


def load_json() -> dict:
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
        return False, "GITHUB_TOKEN ou GITHUB_REPO não configurados nos Secrets do Streamlit."

    url = f"https://api.github.com/repos/{repo}/contents/{file_path}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }

    sha = None
    get_resp = requests.get(url, headers=headers, params={"ref": branch}, timeout=15)
    if get_resp.status_code == 200:
        sha = get_resp.json().get("sha")
    elif get_resp.status_code != 404:
        return False, f"Erro ao ler arquivo no GitHub ({get_resp.status_code}): {get_resp.text}"

    content_str = json.dumps(data, ensure_ascii=False, indent=2)
    encoded_content = base64.b64encode(content_str.encode("utf-8")).decode("utf-8")

    payload = {
        "message": commit_message,
        "content": encoded_content,
        "branch": branch,
    }
    if sha:
        payload["sha"] = sha

    put_resp = requests.put(url, headers=headers, json=payload, timeout=15)
    if put_resp.status_code in (200, 201):
        return True, "Salvo diretamente no GitHub com sucesso!"
    return False, f"Erro ao salvar no GitHub ({put_resp.status_code}): {put_resp.text}"


def find_html() -> Path | None:
    return next((p for p in HTML_CANDIDATES if p.exists()), None)


def extract_js_array(html_text: str, var_name: str, next_marker: str) -> list:
    pattern = rf"const\s+{re.escape(var_name)}\s*=\s*(\[.*?\]);\s*const\s+{re.escape(next_marker)}"
    match = re.search(pattern, html_text, re.S)
    if not match:
        return []
    raw = match.group(1)
    raw = re.sub(r"//.*", "", raw)
    raw = re.sub(r"([{,]\s*)([a-zA-Z0-9_]+)\s*:", r'\1"\2":', raw)
    raw = raw.replace("'", '"')
    raw = re.sub(r",\s*([}\]])", r"\1", raw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return []


def persist_data(data: dict, commit_msg: str) -> None:
    save_json_local(data)
    ok, msg = save_json_to_github(data, commit_msg)
    if ok:
        st.success(msg)
    else:
        st.error(msg)


dados = load_json()
html_path = find_html()
html_text = html_path.read_text(encoding="utf-8") if html_path else ""

if "meta" not in dados:
    dados["meta"] = {
        "torneio": "Copa do Mundo Feminina FIFA 2027",
        "sede": "Brasil",
        "periodo": "24/06/2027 a 25/07/2027",
        "ranking_ref": "07/12/2026",
        "ranking_proxima": "08/03/2027",
    }

if html_text:
    if "grupos" not in dados:
        grupos = extract_js_array(html_text, "GROUPS", "CHAMPIONS")
        if grupos:
            dados["grupos"] = grupos
    if "campeoes" not in dados:
        campeoes = extract_js_array(html_text, "CHAMPIONS", "EDITIONS")
        if campeoes:
            dados["campeoes"] = campeoes
    if "edicoes" not in dados:
        edicoes = extract_js_array(html_text, "EDITIONS", "POSITIONS")
        if edicoes:
            dados["edicoes"] = edicoes
    if "sedes" not in dados:
        sedes = extract_js_array(html_text, "VENUES", "GROUPS")
        if sedes:
            dados["sedes"] = sedes
    if "fifa_ranking" not in dados:
        ranking = extract_js_array(html_text, "FIFA_RANKING", "VENUES")
        if ranking:
            dados["fifa_ranking"] = ranking

if "regras" not in dados:
    dados["regras"] = {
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

st.title("Copa do Mundo Feminina 2027 — Painel Editorial")
st.caption("Todas as abas conectadas ao dados_copa_2027.json • Snapshot original preservado.")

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
    sedes = dados.get("sedes", [])
    jogos_brasil = []
    for v in sedes:
        for m in v.get("matches", []):
            sides = m.get("sides", [])
            if any(str(s).strip() == "Brasil" for s in sides):
                jogos_brasil.append({
                    "data": m.get("date", ""),
                    "hora": m.get("time", ""),
                    "fase": m.get("stage", ""),
                    "confronto": " x ".join(sides),
                    "sede": f"{v.get('city', '')} ({v.get('uf', '')}) - {v.get('stadium', '')}",
                    "status": m.get("status", ""),
                })
    if jogos_brasil:
        st.dataframe(pd.DataFrame(jogos_brasil), use_container_width=True, hide_index=True)
    else:
        st.info("Nenhum jogo do Brasil encontrado em 'sedes'. Edite na aba Sedes & Jogos.")

    cenario = dados.get("brasil_cenario", {
        "primeiro_lugar": "Enfrenta o 2º do Grupo B em 11/07/2027 (17:00), no Maracanã.",
        "segundo_lugar": "Enfrenta o 1º do Grupo B em 11/07/2027 (21:00), na Arena Castelão.",
    })
    c1, c2 = st.columns(2)
    p1 = c1.text_area("Cenário 1º do Grupo A", value=cenario.get("primeiro_lugar", ""))
    p2 = c2.text_area("Cenário 2º do Grupo A", value=cenario.get("segundo_lugar", ""))
    if st.button("Salvar cenário do Brasil", type="primary"):
        dados["brasil_cenario"] = {"primeiro_lugar": p1, "segundo_lugar": p2}
        persist_data(dados, "Atualiza cenário de classificação do Brasil")

# 2. SEDES & JOGOS
with tab_sedes:
    st.subheader("Sedes & Jogos")
    sedes = dados.get("sedes", [])
    if not sedes:
        st.warning("Sem dados de sedes no JSON.")
    else:
        idx_sede = st.selectbox(
            "Cidade-sede",
            range(len(sedes)),
            format_func=lambda i: f"{sedes[i]['city']} ({sedes[i]['uf']}) — {sedes[i]['stadium']}",
        )
        sede = sedes[idx_sede]
        m_df = pd.DataFrame(sede.get("matches", []))
        if not m_df.empty:
            m_df["sides_str"] = m_df["sides"].apply(lambda x: " | ".join(x) if isinstance(x, list) else str(x))
            edited_m = st.data_editor(
                m_df[["date", "time", "stage", "sides_str", "status"]],
                num_rows="dynamic",
                use_container_width=True,
                key=f"editor_sede_{sede['id']}",
                column_config={
                    "date": st.column_config.TextColumn("Data"),
                    "time": st.column_config.TextColumn("Hora"),
                    "stage": st.column_config.TextColumn("Fase/Grupo"),
                    "sides_str": st.column_config.TextColumn("Confronto (separe por |)"),
                    "status": st.column_config.SelectboxColumn("Status", options=["Confirmado", "Mata-mata", "A definir"]),
                },
            )
            if st.button("Salvar jogos desta sede", type="primary"):
                novos_jogos = []
                for _, row in edited_m.iterrows():
                    if not str(row.get("stage", "")).strip() and not str(row.get("sides_str", "")).strip():
                        continue
                    sides_list = [s.strip() for s in str(row.get("sides_str", "")).split("|") if s.strip()]
                    novos_jogos.append({
                        "date": row.get("date", ""),
                        "time": row.get("time", ""),
                        "stage": row.get("stage", ""),
                        "sides": sides_list,
                        "status": row.get("status", "A definir"),
                    })
                dados["sedes"][idx_sede]["matches"] = novos_jogos
                persist_data(dados, f"Atualiza jogos da sede: {sede['city']}")

# 3. SELEÇÕES & ELENCOS
with tab_selecoes:
    st.subheader("Seleções & Elencos")
    grupos = dados.get("grupos", [])
    if not grupos:
        st.warning("Não foi possível carregar os grupos.")
    else:
        col_g, col_t = st.columns(2)
        g_idx = col_g.selectbox("Grupo", range(len(grupos)), format_func=lambda i: grupos[i]["label"])
        grupo = grupos[g_idx]
        t_idx = col_t
