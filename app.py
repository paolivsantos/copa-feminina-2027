import json
import os
from base64 import b64decode, b64encode
from typing import Any, Dict, List, Optional, Tuple

import requests
import streamlit as st

st.set_page_config(
    page_title="Admin • Copa do Mundo Feminina 2027",
    page_icon="⚽",
    layout="wide",
)

DEFAULT_REPO = "paolivsantos/copa-feminina-2027"
DEFAULT_PATH = "dados_copa_2027.json"
DEFAULT_BRANCH = "main"

TAB_OPTIONS: List[Tuple[str, str]] = [
    ("brasil", "Brasil na Copa"),
    ("sedes", "Sedes & Jogos"),
    ("selecoes", "Seleções & Elencos"),
    ("regras", "Regras & Formato"),
    ("campeas", "Quadro de Campeãs"),
    ("ranking", "Ranking FIFA"),
]

DEFAULT_DATA: Dict[str, Any] = {
    "meta": {
        "torneio": "Guia Interativo: Copa do Mundo Feminina 2027",
        "sede": "Brasil",
        "periodo": "24 de junho a 25 de julho de 2027",
        "ranking_ref": "07/12/2026",
        "ranking_proxima": "08/03/2027",
    },
    "exibicao": {
        "mostrar_fichas_jogadoras": False,
        "abas_ocultas": [],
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


def get_github_config() -> Tuple[str, str, str, str]:
    secrets = st.secrets.get("github", {}) if hasattr(st, "secrets") else {}
    token = (
        secrets.get("token")
        or os.getenv("GITHUB_TOKEN", "")
        or st.session_state.get("gh_token_override", "")
    )
    repo = secrets.get("repo") or os.getenv("GITHUB_REPO", DEFAULT_REPO)
    path = secrets.get("path") or os.getenv("GITHUB_PATH", DEFAULT_PATH)
    branch = secrets.get("branch") or os.getenv("GITHUB_BRANCH", DEFAULT_BRANCH)
    return str(token).strip(), str(repo).strip(), str(path).strip(), str(branch).strip()


def normalize_data(raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    data = json.loads(json.dumps(DEFAULT_DATA))
    if not isinstance(raw, dict):
        return data

    for key in ("meta", "brasil_info", "regras"):
        if isinstance(raw.get(key), dict):
            data[key].update(raw[key])

    exib = raw.get("exibicao") or raw.get("ui_config") or {}
    if isinstance(exib, dict):
        data["exibicao"]["mostrar_fichas_jogadoras"] = bool(
            exib.get("mostrar_fichas_jogadoras", False)
        )
        valid_keys = {k for k, _ in TAB_OPTIONS}
        hidden = [
            str(t).strip().lower()
            for t in (exib.get("abas_ocultas") or [])
            if str(t).strip().lower() in valid_keys
        ]
        data["exibicao"]["abas_ocultas"] = list(dict.fromkeys(hidden))

    for key in ("grupos", "sedes", "campeoes", "edicoes", "fifa_ranking"):
        if isinstance(raw.get(key), list):
            data[key] = raw[key]

    return data


def load_json_from_github(
    token: str, repo: str, path: str, branch: str
) -> Tuple[Dict[str, Any], Optional[str], str]:
    api_url = f"https://api.github.com/repos/{repo}/contents/{path}"
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        resp = requests.get(api_url, headers=headers, params={"ref": branch}, timeout=20)
        if resp.status_code == 200:
            payload = resp.json()
            content = b64decode(payload["content"]).decode("utf-8")
            return normalize_data(json.loads(content)), payload.get("sha"), "GitHub API"
    except Exception as exc:
        st.warning(f"Não foi possível ler via GitHub API: {exc}")

    raw_url = f"https://raw.githubusercontent.com/{repo}/{branch}/{path}"
    try:
        resp = requests.get(raw_url, timeout=20)
        if resp.status_code == 200:
            return normalize_data(resp.json()), None, "GitHub Raw (somente leitura)"
    except Exception:
        pass

    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return normalize_data(json.load(f)), None, "Arquivo local"
        except Exception:
            pass

    return normalize_data(None), None, "Padrão em memória"


def save_json_to_github(
    token: str,
    repo: str,
    path: str,
    branch: str,
    sha: Optional[str],
    data: Dict[str, Any],
    commit_message: str,
) -> Tuple[bool, str, Optional[str]]:
    if not token:
        return (
            False,
            "Token do GitHub não configurado (configure em st.secrets['github']['token'] ou na barra lateral).",
            sha,
        )

    api_url = f"https://api.github.com/repos/{repo}/contents/{path}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }

    encoded = b64encode(
        json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    ).decode("utf-8")
    body: Dict[str, Any] = {
        "message": commit_message,
        "content": encoded,
        "branch": branch,
    }
    if sha:
        body["sha"] = sha

    resp = requests.put(api_url, headers=headers, json=body, timeout=25)
    if resp.status_code in (200, 201):
        new_sha = (resp.json().get("content") or {}).get("sha")
        return True, "Publicado no GitHub com sucesso.", new_sha

    return False, f"Erro ao salvar no GitHub ({resp.status_code}): {resp.text}", sha


def ensure_state() -> None:
    token, repo, path, branch = get_github_config()
    if "copa_data" not in st.session_state:
        data, sha, source = load_json_from_github(token, repo, path, branch)
        st.session_state.copa_data = data
        st.session_state.copa_sha = sha
        st.session_state.copa_source = source


def render_sidebar() -> Tuple[str, str, str, str]:
    token, repo, path, branch = get_github_config()
    with st.sidebar:
        st.header("Conexão GitHub")
        st.caption(f"Origem atual: **{st.session_state.get('copa_source', '—')}**")
        st.text_input("Repositório", value=repo, disabled=True)
        st.text_input("Arquivo JSON", value=path, disabled=True)
        st.text_input("Branch", value=branch, disabled=True)

        if not token:
            typed_token = st.text_input(
                "Token temporário (sessão)",
                type="password",
                help="Opcional caso não esteja em st.secrets['github']['token'].",
            )
            if typed_token:
                st.session_state.gh_token_override = typed_token
                token = typed_token.strip()

        if st.button("Recarregar JSON do GitHub", use_container_width=True):
            data, sha, source = load_json_from_github(token, repo, path, branch)
            st.session_state.copa_data = data
            st.session_state.copa_sha = sha
            st.session_state.copa_source = source
            st.rerun()

    return token, repo, path, branch


def tab_exibicao(data: Dict[str, Any]) -> None:
    st.subheader("Controle de Exibição & Visibilidade")
    st.caption("Define o que aparece no widget sem precisar editar o HTML.")

    exib = data.setdefault("exibicao", {"mostrar_fichas_jogadoras": False, "abas_ocultas": []})
    key_to_label = dict(TAB_OPTIONS)
    label_to_key = {v: k for k, v in TAB_OPTIONS}

    current_hidden_labels = [
        key_to_label[k] for k in exib.get("abas_ocultas", []) if k in key_to_label
    ]

    with st.form("form_exibicao"):
        mostrar_fichas = st.checkbox(
            "Mostrar área de Fichas das Jogadoras (aba Seleções & Elencos)",
            value=bool(exib.get("mostrar_fichas_jogadoras", False)),
            help="Desmarque enquanto as convocações/formações oficiais não estiverem definidas.",
        )

        selected_hidden_labels = st.multiselect(
            "Abas ocultas temporariamente",
            options=[label for _, label in TAB_OPTIONS],
            default=current_hidden_labels,
            help="As abas selecionadas somem do menu e dos indicadores no widget.",
        )

        if st.form_submit_button("Aplicar na sessão", type="primary"):
            hidden_keys = [label_to_key[lbl] for lbl in selected_hidden_labels]
            if len(hidden_keys) >= len(TAB_OPTIONS):
                st.error("Não é possível ocultar todas as abas. Deixe ao menos uma visível.")
            else:
                exib["mostrar_fichas_jogadoras"] = bool(mostrar_fichas)
                exib["abas_ocultas"] = hidden_keys
                st.success("Configuração atualizada na sessão. Clique em 'Publicar no GitHub' para salvar.")


def tab_meta_brasil(data: Dict[str, Any]) -> None:
    st.subheader("Metadados & Cenário do Brasil")
    meta = data.setdefault("meta", {})
    brasil = data.setdefault("brasil_info", {})

    with st.form("form_meta_brasil"):
        c1, c2 = st.columns(2)
        with c1:
            meta["torneio"] = st.text_input("Título do guia", value=meta.get("torneio", ""))
            meta["periodo"] = st.text_input("Período", value=meta.get("periodo", ""))
            meta["ranking_ref"] = st.text_input("Referência do ranking", value=meta.get("ranking_ref", ""))
        with c2:
            brasil["grupo"] = st.text_input("Grupo do Brasil", value=brasil.get("grupo", ""))
            brasil["tecnico"] = st.text_input("Técnico", value=brasil.get("tecnico", ""))
            brasil["ranking"] = st.text_input("Ranking do Brasil", value=brasil.get("ranking", ""))

        brasil["primeiro_lugar"] = st.text_area(
            "Cenário 1º lugar do Grupo A",
            value=brasil.get("primeiro_lugar", ""),
            height=70,
        )
        brasil["segundo_lugar"] = st.text_area(
            "Cenário 2º lugar do Grupo A",
            value=brasil.get("segundo_lugar", ""),
            height=70,
        )

        if st.form_submit_button("Salvar na sessão", type="primary"):
            st.success("Metadados e cenário do Brasil atualizados na sessão.")


def tab_partidas(data: Dict[str, Any]) -> None:
    st.subheader("Partidas por Sede (Placar e Narração)")
    sedes: List[Dict[str, Any]] = data.get("sedes", [])
    if not sedes:
        st.info("Nenhuma sede encontrada no JSON.")
        return

    city_names = [f"{s.get('city', 'Sede')} ({s.get('uf', '')})" for s in sedes]
    sede_idx = st.selectbox(
        "Escolha a sede",
        options=range(len(sedes)),
        format_func=lambda i: city_names[i],
    )
    matches = sedes[sede_idx].setdefault("matches", [])
    if not matches:
        st.info("Esta sede não possui partidas cadastradas.")
        return

    match_idx = st.selectbox(
        "Escolha a partida",
        options=range(len(matches)),
        format_func=lambda i: (
            f"{matches[i].get('date', '')} {matches[i].get('time', '')} — "
            f"{' x '.join(matches[i].get('sides', ['A', 'B']))}"
        ),
    )
    m = matches[match_idx]

    with st.form(f"form_match_{sede_idx}_{match_idx}"):
        c1, c2, c3 = st.columns(3)
        with c1:
            sides_raw = " x ".join(m.get("sides", ["", ""]))
            sides_txt = st.text_input("Confronto (Time A x Time B)", value=sides_raw)
        with c2:
            score_txt = st.text_input(
                "Placar (opcional)",
                value=m.get("score", ""),
                placeholder="Ex.: 2 x 0",
            )
        with c3:
            status_txt = st.text_input("Status", value=m.get("status", "A definir"))

        coverage_txt = st.text_input(
            "Link de narração / cobertura (opcional)",
            value=m.get("coverage_url", ""),
            placeholder="https://...",
        )

        if st.form_submit_button("Atualizar partida na sessão", type="primary"):
            parts = [p.strip() for p in sides_txt.split(" x ")]
            if len(parts) == 2:
                m["sides"] = parts
            m["score"] = score_txt.strip()
            m["status"] = status_txt.strip()
            m["coverage_url"] = coverage_txt.strip()
            st.success("Partida atualizada na sessão.")


def tab_repescagem_grupos(data: Dict[str, Any]) -> None:
    st.subheader("Grupos & Seleções (Repescagem)")
    grupos: List[Dict[str, Any]] = data.get("grupos", [])
    if not grupos:
        st.info("Nenhum grupo encontrado no JSON.")
        return

    g_idx = st.selectbox(
        "Grupo",
        options=range(len(grupos)),
        format_func=lambda i: grupos[i].get("label", f"Grupo {chr(65 + i)}"),
    )
    teams = grupos[g_idx].setdefault("teams", [])
    if not teams:
        st.info("Nenhuma seleção neste grupo.")
        return

    t_idx = st.selectbox(
        "Seleção",
        options=range(len(teams)),
        format_func=lambda i: f"{teams[i].get('name', 'Seleção')} ({teams[i].get('code', '')})",
    )
    team = teams[t_idx]

    with st.form(f"form_team_{g_idx}_{t_idx}"):
        c1, c2, c3 = st.columns(3)
        with c1:
            team["name"] = st.text_input("Nome da seleção", value=team.get("name", ""))
        with c2:
            team["code"] = st.text_input("Sigla (3 letras)", value=team.get("code", ""))
        with c3:
            team["ranking"] = st.text_input("Ranking", value=team.get("ranking", ""))

        team["slot"] = st.text_input("Observação / vaga", value=team.get("slot", ""))
        if st.form_submit_button("Salvar seleção na sessão", type="primary"):
            st.success("Seleção atualizada na sessão.")


def tab_regras_editor(data: Dict[str, Any]) -> None:
    st.subheader("Regras & Regulamento")
    regras = data.setdefault("regras", {})

    desempate_atual = "\n".join(str(x) for x in regras.get("desempate", []))
    arbitragem_atual = "\n".join(str(x) for x in regras.get("arbitragem", []))

    with st.form("form_regras"):
        c1, c2, c3 = st.columns(3)
        with c1:
            regras["grupos_titulo"] = st.text_input("Título fase de grupos", value=regras.get("grupos_titulo", ""))
        with c2:
            regras["mata_mata_titulo"] = st.text_input("Título mata-mata", value=regras.get("mata_mata_titulo", ""))
        with c3:
            regras["elenco_titulo"] = st.text_input("Título elencos", value=regras.get("elenco_titulo", ""))

        regras["grupos_texto"] = st.text_area("Texto fase de grupos", value=regras.get("grupos_texto", ""), height=70)
        regras["mata_mata_texto"] = st.text_area("Texto mata-mata", value=regras.get("mata_mata_texto", ""), height=70)
        regras["elenco_texto"] = st.text_area("Texto elencos", value=regras.get("elenco_texto", ""), height=70)

        desempate_txt = st.text_area("Critérios de desempate (1 por linha)", value=desempate_atual, height=130)
        arbitragem_txt = st.text_area("Tecnologia & arbitragem (1 por linha)", value=arbitragem_atual, height=100)

        if st.form_submit_button("Salvar regras na sessão", type="primary"):
            regras["desempate"] = [ln.strip() for ln in desempate_txt.splitlines() if ln.strip()]
            regras["arbitragem"] = [ln.strip() for ln in arbitragem_txt.splitlines() if ln.strip()]
            st.success("Regras atualizadas na sessão.")


def tab_json_bruto(data: Dict[str, Any]) -> None:
    st.subheader("JSON Bruto")
    st.caption("Edite diretamente se precisar ajustar campeãs, edições ou ranking FIFA em lote.")

    raw_text = st.text_area(
        "Conteúdo de dados_copa_2027.json",
        value=json.dumps(data, ensure_ascii=False, indent=2),
        height=420,
    )
    if st.button("Validar e aplicar JSON na sessão"):
        try:
            parsed = json.loads(raw_text)
            st.session_state.copa_data = normalize_data(parsed)
            st.success("JSON válido e aplicado na sessão.")
            st.rerun()
        except Exception as exc:
            st.error(f"JSON inválido: {exc}")


def main() -> None:
    st.title("Painel Admin • Copa do Mundo Feminina 2027")
    ensure_state()
    token, repo, path, branch = render_sidebar()
    data: Dict[str, Any] = st.session_state.copa_data

    exib = data.get("exibicao", {})
    hidden_count = len(exib.get("abas_ocultas", []))
    fichas_status = "Visíveis" if exib.get("mostrar_fichas_jogadoras") else "Ocultas"
    m1, m2, m3 = st.columns(3)
    m1.metric("Fichas das Jogadoras", fichas_status)
    m2.metric("Abas Ocultas", hidden_count)
    m3.metric("Sedes Cadastradas", len(data.get("sedes", [])))

    t_exib, t_meta, t_jogos, t_grupos, t_regras, t_json = st.tabs(
        ["Exibição", "Brasil & Meta", "Partidas", "Grupos / Repescagem", "Regras", "JSON Bruto"]
    )

    with t_exib:
        tab_exibicao(data)
    with t_meta:
        tab_meta_brasil(data)
    with t_jogos:
        tab_partidas(data)
    with t_grupos:
        tab_repescagem_grupos(data)
    with t_regras:
        tab_regras_editor(data)
    with t_json:
        tab_json_bruto(data)

    st.divider()
    c_msg, c_btn = st.columns([3, 1])
    with c_msg:
        commit_msg = st.text_input(
            "Mensagem do commit",
            value="chore: atualiza dados e exibicao da copa 2027",
        )
    with c_btn:
        st.write("")
        if st.button("Publicar no GitHub", type="primary", use_container_width=True):
            ok, msg, new_sha = save_json_to_github(
                token=token,
                repo=repo,
                path=path,
                branch=branch,
                sha=st.session_state.copa_sha,
                data=data,
                commit_message=commit_msg.strip() or "chore: atualiza dados_copa_2027.json",
            )
            if ok:
                st.session_state.copa_sha = new_sha
                st.success(msg)
            else:
                st.error(msg)


if __name__ == "__main__":
    main()
