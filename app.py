import base64
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pandas as pd
import requests
import streamlit as st

st.set_page_config(
    page_title="Admin • Copa do Mundo Feminina 2027",
    page_icon="⚽",
    layout="wide",
)

# Configurações padrão do repositório
DEFAULT_REPO = "paolivsantos/copa-feminina-2027"
DEFAULT_BRANCH = "main"
DEFAULT_JSON_PATH = "dados_copa_2027.json"
RAW_JSON_URL = f"https://raw.githubusercontent.com/{DEFAULT_REPO}/{DEFAULT_BRANCH}/{DEFAULT_JSON_PATH}"

DEFAULT_DATA: dict[str, Any] = {
    "meta": {
        "torneio": "Guia Interativo: Copa do Mundo Feminina 2027",
        "sede": "Brasil",
        "periodo": "24 de junho a 25 de julho de 2027",
        "ranking_ref": "07/12/2026",
        "ranking_proxima": "08/03/2027",
    },
    "brasil_info": {
        "grupo": "Grupo A • País-sede",
        "tecnico": "Arthur Elias",
        "ranking": "#7 FIFA",
        "participacoes": "10ª (100%)",
        "melhor_marca": "Vice (2007)",
        "primeiro_lugar": "Enfrenta o 2º colocado do Grupo B em 11/07/2027 (17:00), no Estádio do Maracanã (Rio de Janeiro).",
        "segundo_lugar": "Enfrenta o 1º colocado do Grupo B em 11/07/2027 (21:00), na Arena Castelão (Fortaleza).",
    },
    "regras": {
        "grupos_titulo": "8 grupos de 4 seleções",
        "grupos_texto": "Cada seleção disputa 3 jogos em turno único dentro da chave. Vitória vale 3 pontos e empate 1 ponto. As 2 melhores de cada grupo avançam às oitavas.",
        "mata_mata_titulo": "16 classificadas • Jogo único",
        "mata_mata_texto": "Oitavas, quartas, semifinais, disputa de 3º lugar e final em partida única. Em caso de empate no tempo normal, há prorrogação (2x15 min) e pênaltis.",
        "elenco_titulo": "23 jogadoras por seleção",
        "elenco_texto": "Cada país inscreve 23 atletas (sendo 3 goleiras). São permitidas até 5 substituições em 3 paradas no tempo normal, mais 1 extra na prorrogação.",
        "desempate": [
            "Maior número de pontos: conquistados em todos os jogos do grupo.",
            "Melhor saldo de gols: em todas as partidas da chave.",
            "Maior número de gols marcados: em todas as partidas do grupo.",
            "Confronto direto: (pontos, saldo e gols apenas entre as equipas empatadas).",
            "Fair Play: menor pontuação disciplinar (cartões amarelos e vermelhos).",
            "Sorteio: realizado pela FIFA caso persista a igualdade absoluta.",
        ],
        "arbitragem": [
            "VAR & Impedimento Semiautomático: rastreamento óptico de alta precisão e anúncio das decisões da arbitragem no sistema de som dos estádios.",
            "Substituição por Concussão: 1 troca adicional permanente em caso de suspeita de traumatismo craniano, sem descontar das 5 substituições regulares.",
            "Acréscimos Rigorosos: compensação integral de tempo perdido com comemorações, atendimento médico, substituições e checagens de VAR.",
        ],
    },
    "grupos": [],
    "sedes": [],
    "campeoes": [],
    "edicoes": [],
    "fifa_ranking": [],
}


def merge_data(base: dict[str, Any], remote: dict[str, Any]) -> dict[str, Any]:
    out = deepcopy(base)
    if not isinstance(remote, dict):
        return out
    out.update({k: v for k, v in remote.items() if k not in {"meta", "brasil_info", "brasil_cenario", "regras"}})
    out["meta"] = {**base.get("meta", {}), **remote.get("meta", {})}
    out["brasil_info"] = {
        **base.get("brasil_info", {}),
        **remote.get("brasil_cenario", {}),
        **remote.get("brasil_info", {}),
    }
    out["regras"] = {**base.get("regras", {}), **remote.get("regras", {})}
    for key in ["grupos", "sedes", "campeoes", "edicoes", "fifa_ranking"]:
        if isinstance(remote.get(key), list):
            out[key] = remote[key]
    return out


def load_initial_data() -> tuple[dict[str, Any], str]:
    local_path = Path(DEFAULT_JSON_PATH)
    if local_path.exists():
        try:
            data = json.loads(local_path.read_text(encoding="utf-8"))
            return merge_data(DEFAULT_DATA, data), f"Arquivo local: {local_path}"
        except Exception as exc:
            st.warning(f"Erro ao ler {local_path}: {exc}")

    try:
        resp = requests.get(f"{RAW_JSON_URL}?t=1", timeout=15)
        if resp.ok:
            return merge_data(DEFAULT_DATA, resp.json()), f"GitHub raw: {DEFAULT_REPO}"
    except Exception as exc:
        st.warning(f"Não foi possível carregar do GitHub: {exc}")

    return deepcopy(DEFAULT_DATA), "Dados padrão (fallback)"


def push_to_github(
    data: dict[str, Any],
    token: str,
    repo: str,
    branch: str,
    path: str,
    message: str,
) -> tuple[bool, str]:
    api_url = f"https://api.github.com/repos/{repo}/contents/{path}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }

    sha = None
    get_resp = requests.get(api_url, headers=headers, params={"ref": branch}, timeout=20)
    if get_resp.status_code == 200:
        sha = get_resp.json().get("sha")
    elif get_resp.status_code != 404:
        return False, f"Erro ao consultar arquivo no GitHub ({get_resp.status_code}): {get_resp.text}"

    content_bytes = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    payload: dict[str, Any] = {
        "message": message,
        "content": base64.b64encode(content_bytes).decode("ascii"),
        "branch": branch,
    }
    if sha:
        payload["sha"] = sha

    put_resp = requests.put(api_url, headers=headers, json=payload, timeout=25)
    if put_resp.status_code in (200, 201):
        return True, "Commit realizado com sucesso no GitHub!"
    return False, f"Erro ao salvar no GitHub ({put_resp.status_code}): {put_resp.text}"


def normalize_list_items(items: list[Any]) -> list[dict[str, str]]:
    rows = []
    for item in items or []:
        if isinstance(item, dict):
            rows.append({
                "titulo": "" if item.get("title") is None else str(item.get("title")).strip(),
                "descricao": "" if item.get("desc") is None else str(item.get("desc")).strip(),
            })
        else:
            text = "" if item is None else str(item)
            if ":" in text:
                title, desc = text.split(":", 1)
                rows.append({"titulo": title.strip(), "descricao": desc.strip()})
            else:
                rows.append({"titulo": text.strip(), "descricao": ""})
    return rows or [{"titulo": "", "descricao": ""}]


def safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


# Estado inicial
if "dados" not in st.session_state:
    loaded, source = load_initial_data()
    st.session_state["dados"] = loaded
    st.session_state["fonte_dados"] = source

dados: dict[str, Any] = st.session_state["dados"]

# Sidebar com controles de recarga e upload
with st.sidebar:
    st.title("⚽ Painel Copa 2027")
    st.caption(f"Origem atual: **{st.session_state.get('fonte_dados', '')}**")

    if st.button("🔄 Recarregar JSON (local/GitHub)", use_container_width=True):
        loaded, source = load_initial_data()
        st.session_state["dados"] = loaded
        st.session_state["fonte_dados"] = source
        st.rerun()

    uploaded = st.file_uploader("Importar JSON manual", type=["json"])
    if uploaded is not None:
        try:
            st.session_state["dados"] = merge_data(DEFAULT_DATA, json.loads(uploaded.read().decode("utf-8")))
            st.session_state["fonte_dados"] = f"Upload: {uploaded.name}"
            st.success("JSON carregado com sucesso!")
            st.rerun()
        except Exception as exc:
            st.error(f"JSON inválido: {exc}")

    st.divider()
    st.markdown("**Resumo dos dados**")
    st.write(f"• Sedes: **{len(dados.get('sedes', []))}**")
    st.write(f"• Grupos: **{len(dados.get('grupos', []))}**")
    st.write(f"• Campeãs: **{len(dados.get('campeoes', []))}**")
    st.write(f"• Finais: **{len(dados.get('edicoes', []))}**")
    st.write(f"• Ranking FIFA: **{len(dados.get('fifa_ranking', []))}**")

st.title("Gerenciador Completo • Copa do Mundo Feminina 2027")
st.caption("Edite todas as informações exibidas no infográfico dinâmico (`dados_copa_2027.json`).")

tabs = st.tabs([
    "🇧🇷 Meta & Brasil",
    "🏟️ Sedes & Jogos",
    "👥 Seleções & Elencos",
    "📋 Regras & Formato",
    "🏆 Quadro de Campeãs",
    "📈 Ranking FIFA",
    "💾 Salvar & Publicar",
])

# ---------------------------------------------------------
# ABA 1: META & BRASIL
# ---------------------------------------------------------
with tabs[0]:
    st.subheader("Cabeçalho / Metadados")
    meta = dados.setdefault("meta", {})
    c1, c2 = st.columns(2)
    with c1:
        meta["torneio"] = st.text_input("Título do Guia", str(meta.get("torneio", "") or ""))
        meta["sede"] = st.text_input("País-sede", str(meta.get("sede", "") or ""))
        meta["periodo"] = st.text_input("Período do torneio", str(meta.get("periodo", "") or ""))
    with c2:
        meta["ranking_ref"] = st.text_input("Data de referência do Ranking FIFA", str(meta.get("ranking_ref", "") or ""))
        meta["ranking_proxima"] = st.text_input("Próxima atualização prevista", str(meta.get("ranking_proxima", "") or ""))

    st.divider()
    st.subheader("Card: Brasil na Copa 2027")
    br = dados.setdefault("brasil_info", {})
    c1, c2, c3 = st.columns(3)
    with c1:
        br["grupo"] = st.text_input("Tag do Grupo", str(br.get("grupo", "") or ""))
        br["tecnico"] = st.text_input("Técnico", str(br.get("tecnico", "") or ""))
    with c2:
        br["ranking"] = st.text_input("Ranking (texto)", str(br.get("ranking", "") or ""))
        br["participacoes"] = st.text_input("Participações", str(br.get("participacoes", "") or ""))
    with c3:
        br["melhor_marca"] = st.text_input("Melhor marca", str(br.get("melhor_marca", "") or ""))

    br["primeiro_lugar"] = st.text_area(
        "Cenário se passar em 1º do Grupo A",
        str(br.get("primeiro_lugar", "") or ""),
        height=80,
    )
    br["segundo_lugar"] = st.text_area(
        "Cenário se passar em 2º do Grupo A",
        str(br.get("segundo_lugar", "") or ""),
        height=80,
    )

# ---------------------------------------------------------
# ABA 2: SEDES & JOGOS
# ---------------------------------------------------------
with tabs[1]:
    sedes = dados.setdefault("sedes", [])
    col_sel, col_add = st.columns([3, 1])
    with col_sel:
        if sedes:
            labels = [f"{i+1}. {s.get('city', 'Cidade')} ({s.get('uf', '')}) — {s.get('stadium', '')}" for i, s in enumerate(sedes)]
            s_idx = st.selectbox("Selecione a cidade-sede para editar", range(len(sedes)), format_func=lambda i: labels[i])
        else:
            s_idx = None
    with col_add:
        st.write("")
        st.write("")
        if st.button("➕ Adicionar nova sede", use_container_width=True):
            sedes.append({
                "city": "Nova Cidade",
                "uf": "UF",
                "stadium": "Estádio",
                "capacity": "—",
                "totalMatches": 0,
                "stages": "",
                "highlight": "",
                "matches": [],
            })
            st.rerun()

    if s_idx is not None and sedes:
        sede = sedes[s_idx]
        c1, c2, c3, c4 = st.columns([2, 1, 2, 1])
        with c1:
            sede["city"] = st.text_input("Cidade", str(sede.get("city", "") or ""), key=f"s_city_{s_idx}")
        with c2:
            sede["uf"] = st.text_input("UF", str(sede.get("uf", "") or ""), key=f"s_uf_{s_idx}")
        with c3:
            sede["stadium"] = st.text_input("Estádio", str(sede.get("stadium", "") or ""), key=f"s_stad_{s_idx}")
        with c4:
            sede["capacity"] = st.text_input("Capacidade", str(sede.get("capacity", "") or ""), key=f"s_cap_{s_idx}")

        c5, c6, c7 = st.columns([1, 2, 2])
        with c5:
            sede["totalMatches"] = st.number_input(
                "Total de jogos",
                min_value=0,
                value=safe_int(sede.get("totalMatches"), len(sede.get("matches", []))),
                step=1,
                key=f"s_tot_{s_idx}",
            )
        with c6:
            sede["stages"] = st.text_input("Fases recebidas", str(sede.get("stages", "") or ""), key=f"s_stg_{s_idx}")
        with c7:
            sede["highlight"] = st.text_input("Destaque / Tag", str(sede.get("highlight", sede.get("tag", "")) or ""), key=f"s_hl_{s_idx}")

        st.markdown("**Agenda de partidas desta sede** *(Placar e Link de narração são opcionais)*")
        match_cols = ["date", "time", "stage", "time_1", "time_2", "score", "status", "coverage_url"]
        match_rows = []
        for m in sede.get("matches", []) or []:
            if not isinstance(m, dict):
                continue
            sides = m.get("sides", ["", ""])
            if isinstance(sides, str):
                parts = [p.strip() for p in sides.split(" x ")]
                t1 = parts[0] if len(parts) > 0 else ""
                t2 = parts[1] if len(parts) > 1 else ""
            elif isinstance(sides, list):
                t1 = "" if len(sides) < 1 or sides[0] is None else str(sides[0])
                t2 = "" if len(sides) < 2 or sides[1] is None else str(sides[1])
            else:
                t1, t2 = "", ""
            status_val = str(m.get("status") or "A definir")
            if status_val not in ["Confirmado", "A definir", "Mata-mata"]:
                status_val = "A definir"
            match_rows.append({
                "date": "" if m.get("date") is None else str(m.get("date")),
                "time": "" if m.get("time") is None else str(m.get("time")),
                "stage": "" if m.get("stage") is None else str(m.get("stage")),
                "time_1": t1,
                "time_2": t2,
                "score": "" if m.get("score") is None else str(m.get("score")),
                "status": status_val,
                "coverage_url": "" if m.get("coverage_url") is None else str(m.get("coverage_url")),
            })

        df_matches = pd.DataFrame(
            match_rows or [{"date": "", "time": "", "stage": "", "time_1": "", "time_2": "", "score": "", "status": "A definir", "coverage_url": ""}],
            columns=match_cols,
        ).astype(str)

        edited_matches = st.data_editor(
            df_matches,
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True,
            key=f"editor_matches_{s_idx}",
            column_config={
                "date": st.column_config.TextColumn("Data"),
                "time": st.column_config.TextColumn("Hora"),
                "stage": st.column_config.TextColumn("Fase / Grupo"),
                "time_1": st.column_config.TextColumn("Mandante"),
                "time_2": st.column_config.TextColumn("Visitante"),
                "score": st.column_config.TextColumn("Placar (opc.)", help="Ex.: 2 x 0 ou 1 (4) x (3) 1"),
                "status": st.column_config.SelectboxColumn(
                    "Status",
                    options=["Confirmado", "A definir", "Mata-mata"],
                ),
                "coverage_url": st.column_config.TextColumn("Link narração (opc.)", help="URL http(s) da página de narração"),
            },
        )
        new_matches = []
        for _, row in edited_matches.iterrows():
            if not any(str(row.get(k, "")).strip() for k in ["date", "time_1", "time_2", "stage"]):
                continue
            item: dict[str, Any] = {
                "date": str(row.get("date", "")).strip(),
                "time": str(row.get("time", "")).strip(),
                "stage": str(row.get("stage", "")).strip(),
                "sides": [str(row.get("time_1", "")).strip(), str(row.get("time_2", "")).strip()],
                "status": str(row.get("status", "A definir")).strip(),
            }
            score_val = str(row.get("score", "")).strip()
            cov_val = str(row.get("coverage_url", "")).strip()
            if score_val:
                item["score"] = score_val
            if cov_val:
                item["coverage_url"] = cov_val
            new_matches.append(item)
        sede["matches"] = new_matches

        if st.button("🗑️ Remover esta sede", key=f"del_sede_{s_idx}"):
            sedes.pop(s_idx)
            st.rerun()

# ---------------------------------------------------------
# ABA 3: SELEÇÕES & ELENCOS
# ---------------------------------------------------------
with tabs[2]:
    grupos = dados.setdefault("grupos", [])
    col_g, col_add_g = st.columns([3, 1])
    with col_g:
        if grupos:
            g_labels = [g.get("label", f"Grupo {chr(65+i)}") for i, g in enumerate(grupos)]
            g_idx = st.selectbox("Grupo", range(len(grupos)), format_func=lambda i: g_labels[i])
        else:
            g_idx = None
    with col_add_g:
        st.write("")
        st.write("")
        if st.button("➕ Adicionar grupo", use_container_width=True):
            grupos.append({"label": f"Grupo {chr(65+len(grupos))}", "teams": []})
            st.rerun()

    if g_idx is not None and grupos:
        grupo = grupos[g_idx]
        grupo["label"] = st.text_input("Rótulo do Grupo", str(grupo.get("label", "") or ""), key=f"g_lbl_{g_idx}")
        teams = grupo.setdefault("teams", [])

        col_t, col_add_t = st.columns([3, 1])
        with col_t:
            if teams:
                t_labels = [f"{t.get('name', 'Seleção')} ({t.get('code', '')})" for t in teams]
                t_idx = st.selectbox("Seleção", range(len(teams)), format_func=lambda i: t_labels[i], key=f"sel_t_{g_idx}")
            else:
                t_idx = None
        with col_add_t:
            st.write("")
            st.write("")
            if st.button("➕ Adicionar seleção", use_container_width=True, key=f"add_t_{g_idx}"):
                teams.append({
                    "name": "Nova Seleção",
                    "code": "NEW",
                    "confed": "FIFA",
                    "coach": "—",
                    "ranking": "—",
                    "appearances": "—",
                    "bestResult": "—",
                    "players": [],
                })
                st.rerun()

        if t_idx is not None and teams:
            team = teams[t_idx]
            c1, c2, c3, c4 = st.columns([2, 1, 2, 2])
            with c1:
                team["name"] = st.text_input("Nome da seleção", str(team.get("name", "") or ""), key=f"t_name_{g_idx}_{t_idx}")
            with c2:
                team["code"] = st.text_input("Sigla", str(team.get("code", "") or ""), key=f"t_code_{g_idx}_{t_idx}")
            with c3:
                team["confed"] = st.text_input("Confederação", str(team.get("confed", "") or ""), key=f"t_conf_{g_idx}_{t_idx}")
            with c4:
                team["coach"] = st.text_input("Técnica(o)", str(team.get("coach", "") or ""), key=f"t_coach_{g_idx}_{t_idx}")

            c5, c6, c7, c8 = st.columns(4)
            with c5:
                team["ranking"] = st.text_input("Ranking", str(team.get("ranking", "") or ""), key=f"t_rank_{g_idx}_{t_idx}")
            with c6:
                team["appearances"] = st.text_input("Copas", str(team.get("appearances", "") or ""), key=f"t_app_{g_idx}_{t_idx}")
            with c7:
                team["bestResult"] = st.text_input("Melhor marca", str(team.get("bestResult", "") or ""), key=f"t_best_{g_idx}_{t_idx}")
            with c8:
                team["slot"] = st.text_input("Subtítulo / Slot", str(team.get("slot", team.get("note", "")) or ""), key=f"t_slot_{g_idx}_{t_idx}")

            st.markdown("**Elenco / Fichas das jogadoras**")
            player_cols = ["num", "name", "pos", "club", "cups"]
            valid_positions = ["GOL", "DEF", "ZAG", "LAT", "MEI", "ATA"]
            p_rows = []
            for p in team.get("players", []) or []:
                if not isinstance(p, dict):
                    continue
                pos_val = str(p.get("pos") or "MEI").upper().strip()
                if pos_val not in valid_positions:
                    pos_val = "MEI"
                p_rows.append({
                    "num": "" if p.get("num") is None else str(p.get("num")),
                    "name": "" if p.get("name") is None else str(p.get("name")),
                    "pos": pos_val,
                    "club": "" if p.get("club") is None else str(p.get("club")),
                    "cups": "" if p.get("cups") is None else str(p.get("cups")),
                })

            df_players = pd.DataFrame(
                p_rows or [{"num": "", "name": "", "pos": "MEI", "club": "", "cups": ""}],
                columns=player_cols,
            ).astype(str)

            edited_players = st.data_editor(
                df_players,
                num_rows="dynamic",
                use_container_width=True,
                hide_index=True,
                key=f"editor_players_{g_idx}_{t_idx}",
                column_config={
                    "num": st.column_config.TextColumn("Nº"),
                    "name": st.column_config.TextColumn("Jogadora"),
                    "pos": st.column_config.SelectboxColumn("Posição", options=valid_positions),
                    "club": st.column_config.TextColumn("Clube"),
                    "cups": st.column_config.TextColumn("Experiência"),
                },
            )
            new_players = []
            for _, row in edited_players.iterrows():
                if not str(row.get("name", "")).strip():
                    continue
                new_players.append({
                    "num": str(row.get("num", "")).strip(),
                    "name": str(row.get("name", "")).strip(),
                    "pos": str(row.get("pos", "")).strip(),
                    "club": str(row.get("club", "")).strip(),
                    "cups": str(row.get("cups", "")).strip(),
                })
            team["players"] = new_players

            if st.button("🗑️ Remover esta seleção", key=f"del_t_{g_idx}_{t_idx}"):
                teams.pop(t_idx)
                st.rerun()

# ---------------------------------------------------------
# ABA 4: REGRAS & FORMATO
# ---------------------------------------------------------
with tabs[3]:
    regras = dados.setdefault("regras", {})
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**Fase 1 • Grupos**")
        regras["grupos_titulo"] = st.text_input("Título", str(regras.get("grupos_titulo", "") or ""), key="r_g_t")
        regras["grupos_texto"] = st.text_area("Texto", str(regras.get("grupos_texto", "") or ""), height=110, key="r_g_x")
    with c2:
        st.markdown("**Fase 2 • Mata-mata**")
        regras["mata_mata_titulo"] = st.text_input("Título", str(regras.get("mata_mata_titulo", "") or ""), key="r_m_t")
        regras["mata_mata_texto"] = st.text_area("Texto", str(regras.get("mata_mata_texto", "") or ""), height=110, key="r_m_x")
    with c3:
        st.markdown("**Elencos & Substituições**")
        regras["elenco_titulo"] = st.text_input("Título", str(regras.get("elenco_titulo", "") or ""), key="r_e_t")
        regras["elenco_texto"] = st.text_area("Texto", str(regras.get("elenco_texto", "") or ""), height=110, key="r_e_x")

    st.divider()
    col_d, col_a = st.columns(2)
    with col_d:
        st.markdown("**Critérios de desempate na fase de grupos**")
        df_des = pd.DataFrame(normalize_list_items(regras.get("desempate", [])), columns=["titulo", "descricao"]).astype(str)
        ed_des = st.data_editor(
            df_des,
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True,
            key="editor_desempate",
            column_config={
                "titulo": st.column_config.TextColumn("Critério (negrito)"),
                "descricao": st.column_config.TextColumn("Descrição"),
            },
        )
        regras["desempate"] = [
            f"{str(r['titulo']).strip()}: {str(r['descricao']).strip()}" if str(r.get("descricao", "")).strip() else str(r.get("titulo", "")).strip()
            for _, r in ed_des.iterrows()
            if str(r.get("titulo", "")).strip()
        ]

    with col_a:
        st.markdown("**Tecnologia & arbitragem**")
        df_arb = pd.DataFrame(normalize_list_items(regras.get("arbitragem", [])), columns=["titulo", "descricao"]).astype(str)
        ed_arb = st.data_editor(
            df_arb,
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True,
            key="editor_arbitragem",
            column_config={
                "titulo": st.column_config.TextColumn("Item (negrito)"),
                "descricao": st.column_config.TextColumn("Descrição"),
            },
        )
        regras["arbitragem"] = [
            f"{str(r['titulo']).strip()}: {str(r['descricao']).strip()}" if str(r.get("descricao", "")).strip() else str(r.get("titulo", "")).strip()
            for _, r in ed_arb.iterrows()
            if str(r.get("titulo", "")).strip()
        ]

# ---------------------------------------------------------
# ABA 5: QUADRO DE CAMPEÃS
# ---------------------------------------------------------
with tabs[4]:
    st.subheader("Ranking histórico de títulos")
    camp_rows = []
    for c in dados.get("campeoes", []) or []:
        if not isinstance(c, dict):
            continue
        camp_rows.append({
            "country": "" if c.get("country") is None else str(c.get("country")),
            "titles": safe_int(c.get("titles"), 0),
            "years": "" if c.get("years") is None else str(c.get("years")),
            "runnersUp": safe_int(c.get("runnersUp"), 0),
            "appearances": safe_int(c.get("appearances"), 0),
        })

    df_camp = pd.DataFrame(
        camp_rows or [{"country": "", "titles": 0, "years": "", "runnersUp": 0, "appearances": 0}],
        columns=["country", "titles", "years", "runnersUp", "appearances"],
    )
    df_camp["country"] = df_camp["country"].astype(str)
    df_camp["years"] = df_camp["years"].astype(str)
    df_camp["titles"] = pd.to_numeric(df_camp["titles"], errors="coerce").fillna(0).astype(int)
    df_camp["runnersUp"] = pd.to_numeric(df_camp["runnersUp"], errors="coerce").fillna(0).astype(int)
    df_camp["appearances"] = pd.to_numeric(df_camp["appearances"], errors="coerce").fillna(0).astype(int)

    ed_camp = st.data_editor(
        df_camp,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        key="editor_campeoes",
        column_config={
            "country": st.column_config.TextColumn("Seleção"),
            "titles": st.column_config.NumberColumn("Títulos", min_value=0, step=1),
            "years": st.column_config.TextColumn("Anos dos títulos"),
            "runnersUp": st.column_config.NumberColumn("Vices", min_value=0, step=1),
            "appearances": st.column_config.NumberColumn("Participações", min_value=0, step=1),
        },
    )
    dados["campeoes"] = [
        {
            "country": str(r.get("country", "")).strip(),
            "titles": safe_int(r.get("titles"), 0),
            "years": str(r.get("years", "")).strip(),
            "runnersUp": safe_int(r.get("runnersUp"), 0),
            "appearances": safe_int(r.get("appearances"), 0),
        }
        for _, r in ed_camp.iterrows()
        if str(r.get("country", "")).strip()
    ]

    st.divider()
    st.subheader("Todas as finais da Copa do Mundo Feminina")
    ed_rows = []
    for e in dados.get("edicoes", []) or []:
        if not isinstance(e, dict):
            continue
        ed_rows.append({
            "year": "" if e.get("year") is None else str(e.get("year")),
            "host": "" if e.get("host") is None else str(e.get("host")),
            "champion": "" if e.get("champion") is None else str(e.get("champion")),
            "score": "" if e.get("score") is None else str(e.get("score")),
            "runnerUp": "" if e.get("runnerUp") is None else str(e.get("runnerUp")),
        })

    df_ed = pd.DataFrame(
        ed_rows or [{"year": "", "host": "", "champion": "", "score": "", "runnerUp": ""}],
        columns=["year", "host", "champion", "score", "runnerUp"],
    ).astype(str)

    ed_ed = st.data_editor(
        df_ed,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        key="editor_edicoes",
        column_config={
            "year": st.column_config.TextColumn("Ano"),
            "host": st.column_config.TextColumn("País-sede"),
            "champion": st.column_config.TextColumn("Campeã"),
            "score": st.column_config.TextColumn("Placar"),
            "runnerUp": st.column_config.TextColumn("Vice-campeã"),
        },
    )
    dados["edicoes"] = [
        {
            "year": str(r.get("year", "")).strip(),
            "host": str(r.get("host", "")).strip(),
            "champion": str(r.get("champion", "")).strip(),
            "score": str(r.get("score", "")).strip(),
            "runnerUp": str(r.get("runnerUp", "")).strip(),
        }
        for _, r in ed_ed.iterrows()
        if str(r.get("year", "")).strip() or str(r.get("champion", "")).strip()
    ]

# ---------------------------------------------------------
# ABA 6: RANKING FIFA
# ---------------------------------------------------------
with tabs[5]:
    st.subheader("Tabela do Ranking Mundial Feminino FIFA")
    valid_confeds = ["UEFA", "CONCACAF", "AFC", "CONMEBOL", "CAF", "OFC"]
    rank_rows = []
    for r in dados.get("fifa_ranking", []) or []:
        if not isinstance(r, dict):
            continue
        conf = str(r.get("confed") or "UEFA").upper().strip()
        if conf not in valid_confeds:
            conf = "UEFA"
        rank_rows.append({
            "rank": safe_int(r.get("rank"), 1),
            "team": "" if r.get("team") is None else str(r.get("team")),
            "confed": conf,
            "points": safe_float(r.get("points"), 0.0),
            "diff": safe_float(r.get("diff"), 0.0),
            "group": "" if r.get("group") is None else str(r.get("group")),
        })

    df_rank = pd.DataFrame(
        rank_rows or [{"rank": 1, "team": "", "confed": "UEFA", "points": 0.0, "diff": 0.0, "group": ""}],
        columns=["rank", "team", "confed", "points", "diff", "group"],
    )
    df_rank["rank"] = pd.to_numeric(df_rank["rank"], errors="coerce").fillna(1).astype(int)
    df_rank["team"] = df_rank["team"].astype(str)
    df_rank["confed"] = df_rank["confed"].astype(str)
    df_rank["points"] = pd.to_numeric(df_rank["points"], errors="coerce").fillna(0.0).astype(float)
    df_rank["diff"] = pd.to_numeric(df_rank["diff"], errors="coerce").fillna(0.0).astype(float)
    df_rank["group"] = df_rank["group"].astype(str)

    ed_rank = st.data_editor(
        df_rank,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        key="editor_ranking",
        column_config={
            "rank": st.column_config.NumberColumn("Pos.", min_value=1, step=1),
            "team": st.column_config.TextColumn("Seleção"),
            "confed": st.column_config.SelectboxColumn("Confed.", options=valid_confeds),
            "points": st.column_config.NumberColumn("Pontos", format="%.2f"),
            "diff": st.column_config.NumberColumn("Var.", format="%.1f"),
            "group": st.column_config.TextColumn("Grupo 2027"),
        },
    )
    dados["fifa_ranking"] = [
        {
            "rank": safe_int(r.get("rank"), 0),
            "team": str(r.get("team", "")).strip(),
            "confed": str(r.get("confed", "")).strip(),
            "points": safe_float(r.get("points"), 0.0),
            "diff": safe_float(r.get("diff"), 0.0),
            "group": str(r.get("group", "")).strip(),
        }
        for _, r in ed_rank.iterrows()
        if str(r.get("team", "")).strip()
    ]

# ---------------------------------------------------------
# ABA 7: SALVAR & PUBLICAR
# ---------------------------------------------------------
with tabs[6]:
    st.subheader("Exportar JSON ou publicar direto no GitHub")
    json_str = json.dumps(dados, ensure_ascii=False, indent=2)

    col_dl, col_local = st.columns(2)
    with col_dl:
        st.download_button(
            "⬇️ Baixar dados_copa_2027.json",
            data=json_str.encode("utf-8"),
            file_name="dados_copa_2027.json",
            mime="application/json",
            use_container_width=True,
        )
    with col_local:
        if st.button("💾 Salvar localmente (dados_copa_2027.json)", use_container_width=True):
            Path(DEFAULT_JSON_PATH).write_text(json_str, encoding="utf-8")
            st.success("Arquivo dados_copa_2027.json salvo localmente!")

    st.divider()
    st.markdown("**Publicar direto na API do GitHub**")
    gh_token = st.text_input(
        "GitHub Token (ou configure `GITHUB_TOKEN` em `st.secrets`)",
        value=st.secrets.get("GITHUB_TOKEN", "") if hasattr(st, "secrets") else "",
        type="password",
    )
    c1, c2, c3 = st.columns([2, 1, 2])
    with c1:
        gh_repo = st.text_input("Repositório", value=DEFAULT_REPO)
    with c2:
        gh_branch = st.text_input("Branch", value=DEFAULT_BRANCH)
    with c3:
        gh_path = st.text_input("Caminho do arquivo", value=DEFAULT_JSON_PATH)
    gh_msg = st.text_input("Mensagem do commit", value="chore: atualiza dados_copa_2027.json via Streamlit")

    if st.button("🚀 Publicar no GitHub", type="primary", use_container_width=True):
        if not gh_token.strip():
            st.error("Informe um GitHub Token com permissão de escrita no repositório.")
        else:
            ok, msg = push_to_github(
                dados,
                gh_token.strip(),
                gh_repo.strip(),
                gh_branch.strip(),
                gh_path.strip(),
                gh_msg.strip(),
            )
            if ok:
                st.success(msg)
            else:
                st.error(msg)

    with st.expander("Pré-visualização do JSON completo"):
        st.code(json_str, language="json")
