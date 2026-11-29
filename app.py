"""Interface : streamlit run app.py

- conversation façon messagerie : historique de la session, « Régénérer », « Nouvelle conversation » ;
- choix du modèle (qwen2.5:7b en local ou gpt-6-luna par l'API, clé modifiable pour la session) et du niveau 0 à 3,
  présentés comme des couloirs de piste (3 par défaut : l'assistant complet ; les autres servent à comparer) ;
- questions de suivi (option) : la question est réécrite en question autonome à partir des derniers échanges
  (src/conversation.py), puis passée au niveau choisi, qui reste inchangé (hors évaluation) ;
- sous chaque réponse : sources citées, durée, tokens, étapes, et la trace complète ;
- niveaux 2 et 3 : toute écriture dans le calendrier attend un clic « Confirmer » ou « Refuser » ;
- à droite : calendrier des semaines à venir (export .ics) et prévisions Open-Meteo à 7 jours (règle R5).

Thème « Piste de nuit » : .streamlit/config.toml et ui/theme.css (présentation seulement, aucune logique).
"""
import html
from datetime import date, timedelta
from pathlib import Path

import streamlit as st

import src.llm as llm
from config import CALENDAR_DIR, LLM_PROVIDER, OPENAI_API_KEY
from src import rules
from src.conversation import standalone_question
from src.levels import get_level, is_available, LEVEL_NAMES
from src.tracing import Trace

st.set_page_config(page_title="Coach Course", page_icon="🏃", layout="wide")
st.markdown(f"<style>{(Path(__file__).parent / 'ui' / 'theme.css').read_text(encoding='utf-8')}</style>",
            unsafe_allow_html=True)

CAL_PATH = CALENDAR_DIR / "utilisateur.ics"
JOURS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
LETTRES = ["L", "M", "M", "J", "V", "S", "D"]
esc = html.escape   # tout texte venant du modèle ou du calendrier est échappé avant d'entrer dans du HTML
state = st.session_state
state.setdefault("turns", [])   # échanges de la session : question, réponse, trace, confirmation éventuelle

LOGO = ('<svg width="28" height="28" viewBox="0 0 28 28" fill="none" aria-hidden="true">'
        '<path d="M3 20c4-9 18-9 22 0" stroke="#F06A43" stroke-width="2" stroke-linecap="round"/>'
        '<path d="M7 20c3-5 11-5 14 0" stroke="#ECEAE4" stroke-width="1.5" stroke-linecap="round" opacity=".55"/>'
        '<path d="M11 20c1.5-2 4.5-2 6 0" stroke="#ECEAE4" stroke-width="1.5" stroke-linecap="round" opacity=".3"/></svg>')
ICON_CAL = ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#F06A43" stroke-width="2" '
            'stroke-linecap="round" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="2"/>'
            '<path d="M3 10h18M8 3v4M16 3v4"/></svg>')


# ------------------------------------------------------------------ barre latérale : modèle et niveau
st.sidebar.markdown(f'<div class="cc-brand">{LOGO}<span>Coach Course</span></div>'
                    '<div class="cc-club">Club Foulées ECE · assistant d\'entraînement</div>', unsafe_allow_html=True)

# Modèle : même code pour les deux, seul l'appel au LLM change (src/llm.py). Les embeddings restent locaux.
MODELS = {"qwen2.5:7b · local": ("ollama", "qwen2.5:7b"),
          "gpt-6-luna · API": ("openai", "gpt-6-luna")}
labels = list(MODELS)
# valeur par défaut fixe (celle du .env) : calculée depuis llm.PROVIDER, elle changerait après chaque choix
# et Streamlit recréerait le widget
default = next((i for i, (prov, _) in enumerate(MODELS.values()) if prov == LLM_PROVIDER), 0)
model_label = st.sidebar.radio("Modèle", labels, index=default, key="modele", horizontal=True)
llm.PROVIDER, llm.MODEL = MODELS[model_label]
# Clé API : celle de .env par défaut ; une clé saisie ici remplace celle-ci pour la session, en mémoire seulement
# (jamais écrite sur le disque, donc jamais versionnée). Usage local : la variable est commune au processus Streamlit.
llm.OPENAI_API_KEY = state.get("api_key") or OPENAI_API_KEY
if llm.PROVIDER == "openai":
    with st.sidebar.expander("Clé API OpenAI", expanded=not llm.OPENAI_API_KEY):
        if state.get("api_key"):
            st.caption(f"Clé saisie pour cette session : …{state.api_key[-4:]}")
        elif OPENAI_API_KEY:
            st.caption(f"Clé du fichier .env : …{OPENAI_API_KEY[-4:]}")
        else:
            st.error("Aucune clé : en saisir une ci-dessous, ou l'ajouter dans .env.")
        with st.form("cle_api", clear_on_submit=True, border=False):
            new_key = st.text_input("Nouvelle clé", type="password", placeholder="Coller la clé ici")
            if st.form_submit_button("Mettre à jour la clé", use_container_width=True) and new_key.strip():
                state.api_key = new_key.strip()
                st.rerun()
        if state.get("api_key") and st.button("Revenir à la clé du .env", use_container_width=True):
            del state["api_key"]
            st.rerun()
        st.caption("Gardée en mémoire pour cette session seulement : jamais écrite sur le disque ni envoyée sur "
                   "GitHub. Ne pas la coller ailleurs (code, captures, vidéo).")
    if not llm.OPENAI_REASONING_EFFORT:
        llm.OPENAI_REASONING_EFFORT = "none"   # configuration mesurée dans le rapport (sans raisonnement)
st.sidebar.caption("Les embeddings (bge-m3) restent calculés en local par Ollama.")

levels = [n for n in LEVEL_NAMES if is_available(n)]
# le chiffre en tête du libellé est affiché en grand par le thème (couloir de piste)
level = st.sidebar.radio("Couloir · niveau", levels, index=levels.index(3) if 3 in levels else len(levels) - 1,
                         format_func=lambda n: f"{n} {LEVEL_NAMES[n]}", key="niveau")
st.sidebar.caption({0: "LLM seul, sans documents ni outils.",
                    1: "Recherche dans les documents du club, réponses sourcées.",
                    2: "Agent avec outils : allures, météo, calendrier (écriture confirmée).",
                    3: "Assistant complet : un orchestrateur confie la demande à l'agent documentaire (RAG) "
                       "ou à l'agent actions (outils)."}.get(level, "")
                   + " Les couloirs 0 à 2 servent à comparer ce que chaque étape apporte.")

follow_up = st.sidebar.toggle("Questions de suivi", value=True, key="suivi",
                              help="La question est réécrite à partir des derniers échanges avant d'être passée au "
                                   "niveau (« et pour la semaine 2 ? »). Hors évaluation : le jeu de test ne contient "
                                   "que des questions isolées.")
if st.sidebar.button("Nouvelle conversation", use_container_width=True):
    state.turns = []
    st.rerun()


# ------------------------------------------------------------------ calendrier et météo (colonne de droite)
WEEK_LABELS = ["Cette semaine", "Semaine prochaine", "Dans 2 semaines", "Dans 3 semaines"]


def week_html(label, monday, seances, today):
    """Une semaine : en-tête (km), 7 cases avec un point par séance (orangé si intense), puis la liste."""
    total = sum(float(s.get("km") or 0) for s in seances)
    by_day = {}
    for s in seances:
        by_day.setdefault(date.fromisoformat(str(s["date"])), []).append(s)
    cells = []
    for k in range(7):
        d = monday + timedelta(days=k)
        day = by_day.get(d, [])
        dot = "cc-hot" if any(s.get("intense") for s in day) else "cc-easy" if day else ""
        cls = "cc-day" + (" cc-busy" if day else "") + (" cc-today" if d == today else "")
        cells.append(f'<div class="{cls}"><span class="cc-l">{LETTRES[k]}</span><span class="cc-n">{d.day:02d}</span>'
                     f'<span class="cc-dot {dot}"></span></div>')
    rows = []
    for s in sorted(seances, key=lambda x: str(x["date"])):
        d = date.fromisoformat(str(s["date"]))
        km = f"{s['km']:g} km" if isinstance(s.get("km"), (int, float)) else ""
        rows.append(f'<div class="cc-row"><span class="cc-rd">{JOURS[d.weekday()]} {d.strftime("%d/%m")}</span>'
                    f'<span class="cc-rt">{esc(str(s.get("titre", "")))}</span><span class="cc-rk">{km}</span></div>')
    km_label = f'<span class="cc-km">{total:g} km</span>' if seances else ""
    return (f'<div class="cc-sec"><h2>{label}</h2>{km_label}</div><div class="cc-strip">{"".join(cells)}</div>'
            + "".join(rows))


def show_calendar():
    from src.tools import impl
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    try:
        res = impl.lire_calendrier({"date_debut": today.isoformat(),
                                    "date_fin": (monday + timedelta(days=27)).isoformat()},
                                   {"calendar_path": CAL_PATH})
    except Exception as e:
        st.markdown('<div class="cc-sec"><h2>Mon calendrier</h2></div>', unsafe_allow_html=True)
        st.caption(f"Calendrier illisible : {e}")
        return
    weeks = {}
    for s in res["seances"]:
        w = (date.fromisoformat(str(s["date"])) - monday).days // 7
        weeks.setdefault(min(w, 3), []).append(s)
    parts = []
    if not weeks:   # calendrier vide : la semaine prochaine, vierge, et un exemple de demande
        parts.append(week_html(WEEK_LABELS[1], monday + timedelta(days=7), [], today))
        parts.append('<p class="cc-empty">Aucune séance prévue. Demande par exemple : « Ajoute la semaine 1 du plan '
                     '10 km la semaine prochaine. »</p>')
    for w in sorted(weeks):
        parts.append(week_html(WEEK_LABELS[w], monday + timedelta(days=7 * w), weeks[w], today))
    st.markdown("".join(parts), unsafe_allow_html=True)
    if CAL_PATH.exists():
        st.download_button("Exporter le calendrier (.ics)", CAL_PATH.read_bytes(),
                           file_name="coach-course.ics", mime="text/calendar", use_container_width=True,
                           help="À importer dans Google Agenda, Outlook ou Calendrier.")


@st.cache_data(ttl=1800, show_spinner=False)
def forecast(day):
    from src.tools import impl
    return impl.previsions(day, 7)


def weather_svg(f):
    """Icône au trait selon le code météo Open-Meteo (orage, pluie ou neige, nuages, soleil)."""
    stroke = "#F06A43" if f["orage"] else "#C9C6BE"
    cloud = '<path d="M7 16a4 4 0 0 1 .5-8A5.5 5.5 0 0 1 18 9a3.5 3.5 0 0 1 0 7z"/>'
    if f["orage"]:
        body = '<path d="M7 15a4 4 0 0 1 .5-8A5.5 5.5 0 0 1 18 8a3.5 3.5 0 0 1 0 7"/><path d="M12 12l-2 4h3l-2 4"/>'
    elif f["code"] >= 51:
        body = '<path d="M7 13a4 4 0 0 1 .5-8A5.5 5.5 0 0 1 18 6a3.5 3.5 0 0 1 0 7"/><path d="M8 17l-1 3M12 17l-1 3M16 17l-1 3"/>'
    elif f["code"] >= 2:
        body = cloud
    else:
        body = ('<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 '
                '12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>')
    return (f'<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="{stroke}" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{body}</svg>')


def show_weather():
    head = '<div class="cc-sec"><h2>Météo · Paris</h2><span class="cc-src">Open-Meteo</span></div>'
    try:
        days = forecast(date.today().isoformat())
    except Exception:
        st.markdown(head + '<p class="cc-empty">Prévisions indisponibles (pas de réseau ?). L\'agent ne bloque alors '
                    'pas sur la règle R5.</p>', unsafe_allow_html=True)
        return
    cells, notes = [], []
    for f in days:
        d = date.fromisoformat(f["date"])
        alert = ""
        if f["orage"] or f["vent_kmh"] > rules.WIND_KMH:
            alert = "séance reportée par l'agent"
        elif f["tmax_c"] > rules.HOT_C:
            alert = "pas de séance intense"
        if alert:
            notes.append(f'<b>{JOURS[d.weekday()].capitalize()} {d.day} :</b> {alert} (règle R5).')
        cells.append(f'<div class="cc-wd{" cc-alert" if alert else ""}"><span class="cc-l">{LETTRES[d.weekday()]}</span>'
                     f'{weather_svg(f)}<span class="cc-t">{f["tmax_c"]:.0f}°</span>'
                     f'<span class="cc-w" title="vent en km/h">{f["vent_kmh"]:.0f}</span></div>')
    note = (f'<p class="cc-note">{" ".join(notes)}</p>' if notes
            else '<p class="cc-note">Aucune alerte : vent, orage et chaleur vérifiés par le code avant tout ajout.</p>')
    note = '<p class="cc-units">Température maximale en °C, vent en km/h.</p>' + note
    st.markdown(head + f'<div class="cc-wx">{"".join(cells)}</div>' + note, unsafe_allow_html=True)


# ------------------------------------------------------------------ exécution d'une question
def run_turn(question, history):
    """Passe la question (réécrite si besoin) au niveau choisi ; renvoie l'échange à afficher."""
    module = get_level(level)
    trace = Trace(level=level, question=question)
    asked = standalone_question(question, history, trace) if follow_up and history else question
    if getattr(module, "USES_TOOLS", False):
        # None = « en attente » : l'agent s'arrête et l'interface demande la confirmation
        out = module.answer(asked, trace, confirm=lambda name, args: None, context={"calendar_path": CAL_PATH})
    else:
        out = module.answer(asked, trace)
    data = trace.close(out)
    return {"question": question, "asked": asked, "answer": out["answer"], "out": out, "data": data,
            "level": level, "model": llm.MODEL, "pending": out.get("pending_write"), "decision": None}


def history_for(turns):
    return [{"question": t["asked"], "answer": t["answer"]} for t in turns]


def confirm(i, accepted):
    turn = state.turns[i]
    agent = get_level(turn["level"])
    trace = Trace(level=turn["level"], question=f"[{'confirmation' if accepted else 'refus'}] {turn['asked']}")
    if accepted:
        result, error = agent.execute_confirmed(turn["pending"]["args"], trace, context={"calendar_path": CAL_PATH})
        trace.close({"confirmation": "acceptée", "result": result, "error": error})
        if error:
            turn["decision"] = ("error", f"Erreur : {error}")
        elif result.get("refuse"):
            turn["decision"] = ("error", "Refusé par les règles du club : " + " ".join(result["violations"]))
        else:
            turn["decision"] = ("success", f"{result.get('ajoutees', 0)} séance(s) ajoutée(s) au calendrier.")
    else:
        trace.log("confirmation", decision="refusée par l'utilisateur")
        trace.close({"confirmation": "refusée"})
        turn["decision"] = ("info", "Rien n'a été modifié.")
    turn["pending"] = None


def show_trace(data):
    with st.expander(f"Trace de l'exécution · {len(data['steps'])} étapes"):
        for i, step in enumerate(data["steps"], 1):
            if step["type"] == "tool":
                st.markdown(f"**{i}. Outil `{step['name']}`**" + (" (erreur)" if step.get("error") else ""))
                st.json({"arguments": step["args"], "résultat": step.get("error") or step["result"]}, expanded=False)
            elif step["type"] == "llm":
                st.markdown(f"**{i}. LLM** ({step.get('note', '')}) · {step['tokens']} tokens · {step['latency_s']} s")
            else:
                st.markdown(f"**{i}. {step['type']}**")
                st.json({k: v for k, v in step.items() if k != "type"}, expanded=False)


def confirmation_card(i, turn):
    seances = turn["pending"]["args"]["seances"]
    km = sum(float(s.get("km") or 0) for s in seances)
    rows = []
    for s in seances:
        try:
            d = date.fromisoformat(str(s["date"]))
            day = f"{JOURS[d.weekday()]} {d.strftime('%d/%m')}"
        except (KeyError, ValueError):
            day = esc(str(s.get("jour", "")))
        hot = s.get("type") in ("allure_semi", "allure_10km", "seuil", "fractionne")
        kmv = f"{s['km']:g} km" if isinstance(s.get("km"), (int, float)) else ""
        rows.append(f'<tr><td class="cc-d">{day}</td><td>{esc(str(s.get("titre", "")))}</td>'
                    f'<td><span class="cc-tag{" cc-hot" if hot else ""}">{"intense" if hot else esc(str(s.get("type", "")))}'
                    f'</span></td><td class="cc-km">{kmv}</td></tr>')
    with st.container(border=True, key=f"carte_{i}"):
        st.markdown(f'<div class="cc-card-head"><span class="cc-card-title">{ICON_CAL}Confirmation requise</span>'
                    f'<span class="cc-meta">{len(seances)} séance(s) · {km:g} km · règles du club vérifiées</span></div>'
                    f'<div class="cc-table-wrap"><table class="cc-table"><tbody>{"".join(rows)}</tbody></table></div>',
                    unsafe_allow_html=True)
        col_ok, col_no, _ = st.columns([1.3, 1, 1.4])
        if col_ok.button("Confirmer l'ajout", type="primary", key=f"ok_{i}", use_container_width=True):
            confirm(i, True)
            st.rerun()
        if col_no.button("Refuser", key=f"no_{i}", use_container_width=True):
            confirm(i, False)
            st.rerun()


def show_turn(i, turn):
    last = i == len(state.turns) - 1
    with st.chat_message("user"):
        st.markdown(turn["question"])
    with st.chat_message("assistant"):
        st.markdown('<span class="cc-coach">COACH</span>' + (
            f' <span class="cc-asked">· question comprise : {esc(turn["asked"])}</span>'
            if turn["asked"] != turn["question"] else ""), unsafe_allow_html=True)
        answer = turn["answer"]
        if turn["decision"] and answer.startswith("Je propose d'ajouter ces séances"):
            answer = answer.replace("Je propose d'ajouter ces séances à ton calendrier. Tu confirmes ?",
                                    "Proposition d'ajout au calendrier :", 1)
        st.markdown(answer)
        out, data = turn["out"], turn["data"]
        chips = "".join(f'<span class="cc-chip">{esc(s)}</span>' for s in out.get("sources", []))
        if not chips and out.get("abstained"):
            chips = '<span class="cc-chip cc-warn">abstention : absent des documents du club</span>'
        st.markdown(f'<div class="cc-foot">{chips}<span class="cc-meta">{esc(turn["model"])} · couloir {turn["level"]} · '
                    f'{data["duration_s"]:.1f} s · {data["total_tokens"]} tokens</span></div>', unsafe_allow_html=True)

        if turn["pending"]:
            confirmation_card(i, turn)
        if turn["decision"]:
            getattr(st, turn["decision"][0])(turn["decision"][1])
        show_trace(data)
        if last and not turn["pending"] and st.button("Régénérer", key=f"regen_{i}",
                                                     help="Repose la même question avec le modèle et le niveau choisis"):
            with st.spinner("Réflexion…"):
                state.turns[-1] = run_turn(turn["question"], history_for(state.turns[:-1]))
            st.rerun()


# ------------------------------------------------------------------ page principale
EXEMPLES = ["Quelle est la séance de fractionné de la semaine 6 du plan 10 km ?",
            "Ma VMA est de 15 km/h, quelles sont mes allures ?",
            "Ajoute la semaine 1 du plan 10 km dans mon calendrier la semaine prochaine."]

col_chat, col_side = st.columns([2.2, 1], gap="large")
with col_side:
    show_calendar()
    st.markdown('<div class="cc-spacer"></div>', unsafe_allow_html=True)
    show_weather()

with col_chat:
    st.markdown(f'<div class="cc-head"><h1>Conversation</h1><span class="cc-meta">couloir {level} · '
                f'{esc(LEVEL_NAMES[level])} · {esc(llm.MODEL)}</span></div>', unsafe_allow_html=True)
    # zone de conversation de hauteur fixe : le calendrier et la météo restent visibles à côté
    chat_box = st.container(height=600, border=False)
    suggested = None
    with chat_box:
        if not state.turns:
            st.markdown('<p class="cc-empty">Pose une question sur les plans du club, demande tes allures ou planifie '
                        'une semaine. Par exemple :</p>', unsafe_allow_html=True)
            for k, ex in enumerate(EXEMPLES):
                if st.button(ex, key=f"exemple_{k}"):
                    suggested = ex
        for i, turn in enumerate(state.turns):
            show_turn(i, turn)

    pending = any(t["pending"] for t in state.turns)
    question = st.chat_input("Confirme ou refuse l'action en attente avant de continuer" if pending
                             else "Pose ta question au coach…", disabled=pending) or suggested
    if question and question.strip():
        with chat_box:
            with st.chat_message("user"):
                st.markdown(question)
            with st.chat_message("assistant"):
                with st.spinner("Réflexion…"):
                    turn = run_turn(question, history_for(state.turns))
        state.turns.append(turn)
        st.rerun()
