"""Module 6 — Performance et validation : comparer les routes, vérifier les contraintes, tester la sensibilité."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard import data
from dashboard.ui import ROUTE_COLORS, TEXTE_DOUX, fmt, header, kpi, note, plotly_nuit

COULEURS = {**ROUTE_COLORS, "E1": "#F4D35E"}
NOMS = {"A": "Prévue 1912", "B1": "Durée", "B3": "Équilibre", "B2": "Sécurité", "C1": "Nouvelle alerte",
        "E1": "Charbon"}
GRILLE = "rgba(227,236,245,0.08)"
R_INT = 70.6

if not data.neo4j_disponible():
    st.error("Neo4j n'est pas joignable. Démarre ta base (Running) puis recharge la page.")
    st.stop()

with st.spinner("OR-Tools résout une soixantaine de programmes linéaires…"):
    P = data.performance()
df = P["comparaison"].copy()
df["nom"] = df["id"].map(NOMS)
df["etiquette"] = df["id"] + " · " + df["nom"]
df["tick"] = df["id"] + "<br>" + df["nom"]                 # étiquette sur deux lignes, lisible sans rotation
opt = df[df["id"] != "A"]
ecart_poster = (df["T_h"] - df["T_h_poster"]).dropna().abs().max()


def axes(fig, titre_y: str, **kw):
    fig.update_xaxes(showgrid=False, tickfont=dict(color=TEXTE_DOUX))
    fig.update_yaxes(title=titre_y, gridcolor=GRILLE, zeroline=False, tickfont=dict(color=TEXTE_DOUX), **kw)
    return fig


def barres(col: str, titre_y: str, texte, hover: str, h: int = 290, custom=None):
    fig = go.Figure(go.Bar(
        x=df["tick"], y=df[col], customdata=custom,
        marker_color=[COULEURS[i] for i in df["id"]], marker_line_width=0,
        text=texte, textposition="outside", textfont=dict(color="#E3ECF5"), cliponaxis=False,
        hovertemplate="<b>%{x}</b><br>" + hover + "<extra></extra>"))
    fig.update_layout(bargap=0.35, separators=", ")
    st.plotly_chart(axes(plotly_nuit(fig, h), titre_y, rangemode="tozero"), width="stretch",
                    config={"displayModeBar": False})


header("Module 6 · Performance et validation", "Quelle route choisir ?",
       "Six routes comparées avec la même règle : toutes évaluées face aux 5 alertes du 14 avril. "
       "Puis on vérifie les contraintes et on teste la robustesse des résultats.")

k1, k2, k3, k4 = st.columns(4)
with k1:
    kpi("Routes", f"{len(df)}", "1 prévue + 5 calculées", "S")
with k2:
    kpi("Contraintes", f"{int(opt['contraintes_ok'].sum())} / {len(opt)}",
        f"route prévue : {int(df.loc[df.id == 'A', 'arcs_non_surs'].iloc[0])} arcs non sûrs", "S")
with k3:
    kpi("Vs poster", f"≤ {fmt(ecart_poster)} h", "écart max sur la durée", "S")
with k4:
    kpi("Variantes", f"{P['alpha']['route_no'].max()}", "routes distinctes, α de 0 à 1", "S")

t1, t2, t3, t4 = st.tabs(["Comparer les routes", "Respect des contraintes", "Sensibilité", "Face au poster"])

# ---------------------------------------------------------------- 1. comparaison
with t1:
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown("**Durée de la traversée**")
        barres("T_h", "heures", [f"{fmt(v)} h" for v in df["T_h"]], "%{y:.1f} h")
        st.markdown("**Exposition au risque** (route prévue = 100)")
        barres("R", "indice", [fmt(v, 0) for v in df["R"]], "exposition %{y:.1f}")
    with c2:
        st.markdown("**Distance parcourue**")
        barres("distance_nm", "milles marins", [fmt(v, 0) for v in df["distance_nm"]], "%{y:,.0f} milles")
        st.markdown("**Charbon brûlé** (et CO₂ = 2,44 × charbon)")
        barres("charbon_t", "tonnes de charbon",
               [f"{fmt(c, 0)} t" for c in df["charbon_t"]],
               "%{y:,.0f} t de charbon<br>%{customdata:,.0f} t de CO₂", custom=df["CO2_t"])
    st.markdown("**Le compromis : gagner du temps ou s'éloigner des glaces**")
    fig = go.Figure()
    # deux stratégies qui donnent la même route forment un seul point : « B1 = C1 »
    for (T, R), g in df.groupby(["T_h", "R"], sort=False):
        nom = " = ".join(g["id"]) + " · " + " / ".join(g["nom"])
        fig.add_trace(go.Scatter(
            x=[T], y=[R], mode="markers+text", text=[nom],
                        textposition={"B3": "middle left", "B2": "middle right"}.get(g["id"].iloc[0], "top center"),
            textfont=dict(color="#E3ECF5", size=12),
            marker=dict(size=14, color=COULEURS[g["id"].iloc[0]], line=dict(color="#07131F", width=2)),
            hovertemplate=f"<b>{nom}</b><br>%{{x:.1f}} h · exposition %{{y:.1f}}<extra></extra>",
            showlegend=False))
    fig.update_layout(separators=", ")
    axes(plotly_nuit(fig, 330), "exposition (route prévue = 100)", range=[-12, 115])
    fig.update_xaxes(title="durée (h)", showgrid=True, gridcolor=GRILLE)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    v = df.set_index("id")
    lecture = [f"**La sécurité coûte du temps** : de B1 à B2, l'exposition passe de {fmt(v.R['B1'], 0)} à "
               f"{fmt(v.R['B2'], 0)} pour {fmt(v.T_h['B2'] - v.T_h['B1'])} h de plus."]
    if v.chemin["B1"] == v.chemin["C1"]:
        lecture.append("**B1 et C1 sont la même route** : dans notre réseau, les alertes reçues après 14 h ne "
                       "changent pas la route déjà choisie avec α = 0,9.")
    lecture.append(f"**E1 ralentit pour économiser** : {fmt(100 * (1 - v.charbon_t['E1'] / v.charbon_t['B1']), 0)} % "
                   f"de charbon en moins que B1, mais {fmt(v.T_h['E1'] - v.T_h['B1'])} h de mer en plus.")
    st.markdown("\n".join(f"- {t}" for t in lecture))
    with st.expander("Tableau complet"):
        t = df[["etiquette", "alertes", "statut", "T_h", "dT_h", "distance_nm", "v_moy", "R", "charbon_t",
                "CO2_t", "marge_nm", "lat_min"]].rename(columns={
            "etiquette": "Route", "alertes": "Alertes connues au calcul", "statut": "Statut", "T_h": "Durée (h)",
            "dT_h": "Écart vs prévue (h)", "distance_nm": "Distance (milles)", "v_moy": "Vitesse moy. (nœuds)",
            "R": "Exposition", "charbon_t": "Charbon (t)", "CO2_t": "CO₂ (t)", "marge_nm": "Marge (milles)",
            "lat_min": "Latitude min (°N)"})
        st.dataframe(t.round(1), hide_index=True, width="stretch")

# ---------------------------------------------------------------- 2. contraintes
with t2:
    def coche(ok: bool, detail: str = "") -> str:
        return ("✅ respectée" if ok else "❌ violée") + (f" ({detail})" if detail else "")

    lignes = {
        "Flux : un chemin continu QUE → NYC": [coche(bool(r.flux_ok)) for r in df.itertuples()],
        "A_safe : aucun arc avec ρS > 0,5": [coche(r.arcs_non_surs == 0, f"{r.arcs_non_surs} arcs" if r.arcs_non_surs
                                                   else "") for r in df.itertuples()],
        "Couloir : 47°W franchi au sud de 42°N": [coche(bool(r.couloir_ok)) for r in df.itertuples()],
        "ρS maximal le long de la route (seuil 0,5)": ["< 0,01" if r.rho_max < 0.01 else fmt(r.rho_max, 2)
                                                        for r in df.itertuples()],
        "Simplexe : solution entière (0 valeur fractionnaire)": [
            "route imposée" if r.id == "A" else ("✅ oui" if r.fractionnaires == 0 else f"❌ non ({int(r.fractionnaires)})")
            for r in df.itertuples()],
    }
    st.dataframe(pd.DataFrame(lignes, index=df["etiquette"]).T, width="stretch")
    st.markdown("**Distance minimale aux zones signalées**")
    fig = go.Figure(go.Bar(
        x=df["tick"], y=df["marge_nm"], marker_color=[COULEURS[i] for i in df["id"]], marker_line_width=0,
        text=[f"{fmt(v, 0)} mi" for v in df["marge_nm"]], textposition="outside", cliponaxis=False,
        textfont=dict(color="#E3ECF5"), hovertemplate="<b>%{x}</b><br>%{y:.0f} milles<extra></extra>"))
    fig.add_hline(y=R_INT, line=dict(color="#FF5E57", width=2, dash="dash"),
                  annotation_text="rayon interdit : 70,6 milles", annotation_position="top left",
                  annotation_font_color="#FF5E57")
    fig.update_layout(bargap=0.35)
    st.plotly_chart(axes(plotly_nuit(fig, 300), "milles marins", rangemode="tozero"), width="stretch",
                    config={"displayModeBar": False})
    st.caption("La route prévue de 1912 passe à 0 mille de deux zones signalées : elle longe 42°N, comme le segment "
               "signalé par le Caronia, et traverse la boîte du Mesaba. "
               "Toutes les routes calculées restent au-delà de la ligne rouge, car le solveur ne peut pas utiliser "
               "un arc interdit.")

# ---------------------------------------------------------------- 3. sensibilité
with t3:
    sa, sr, sc = P["alpha"], P["rayon"], P["charbon"]
    st.markdown("**① Le poids donné à la durée (α, avec β = 1 − α)**")
    c1, c2 = st.columns(2, gap="large")
    reperes = {0.1: "B2", 0.5: "B3", 0.9: "B1"}
    for col, var, titre, unite in [(c1, "T_h", "Durée (h)", "h"), (c2, "R", "Exposition (prévue = 100)", "")]:
        fig = go.Figure(go.Scatter(x=sa["alpha"], y=sa[var], mode="lines+markers", line=dict(color="#2EC4B6", width=2,
                                   shape="hv"), marker=dict(size=6),
                                   hovertemplate="α = %{x}<br>%{y:.1f} " + unite + "<extra></extra>"))
        for a, sid in reperes.items():
            y = sa.loc[sa["alpha"] == a, var].iloc[0]
            fig.add_trace(go.Scatter(x=[a], y=[y], mode="markers+text", text=[sid], textposition="top center",
                                     marker=dict(size=12, color=COULEURS[sid], line=dict(color="#07131F", width=2)),
                                     textfont=dict(color="#E3ECF5"), hoverinfo="skip", showlegend=False))
        fig.update_layout(showlegend=False)
        axes(plotly_nuit(fig, 260), titre)
        fig.update_xaxes(title="α (poids de la durée)")
        col.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    a09, a10 = sa[sa.alpha == 0.9].iloc[0], sa[sa.alpha == 1.0].iloc[0]
    st.caption(f"{sa['route_no'].max()} routes différentes sur 41 valeurs de α : la solution change par paliers. "
               f"Entre α = 0,9 et α = 1, on gagne {fmt(a09.T_h - a10.T_h)} h mais l'exposition passe de "
               f"{fmt(a09.R, 0)} à {fmt(a10.R, 0)} : le petit poids du risque protège beaucoup.")

    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown("**② Le rayon de sécurité**")
        ok = sr[sr["statut"] == "OPTIMAL"]
        inf = sr[sr["statut"] != "OPTIMAL"]
        fig = go.Figure(go.Scatter(x=ok["rayon_nm"], y=ok["T_h"], mode="lines+markers",
                                   line=dict(color="#2EC4B6", width=2), marker=dict(size=8),
                                   hovertemplate="rayon %{x:.0f} milles<br>%{y:.1f} h<extra></extra>"))
        if len(inf):
            fig.add_vrect(x0=(ok["rayon_nm"].max() + inf["rayon_nm"].min()) / 2, x1=sr["rayon_nm"].max() + 10,
                          fillcolor="#FF5E57", opacity=0.12, line_width=0,
                          annotation_text="INFAISABLE", annotation_position="top left",
                          annotation_font_color="#FF5E57")
        fig.add_vline(x=R_INT, line=dict(color=TEXTE_DOUX, dash="dot"), annotation_text="poster",
                      annotation_font_color=TEXTE_DOUX)
        axes(plotly_nuit(fig, 280), "durée (h)")
        fig.update_xaxes(title="rayon interdit (milles)", range=[20, sr["rayon_nm"].max() + 10])
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        stable = ok[ok["T_h"] <= ok["T_h"].iloc[0] + 0.05]["rayon_nm"].max()
        st.caption(f"Jusqu'à {fmt(stable, 0)} milles, la route ne bouge pas : la pénalité la tient déjà loin. "
                   f"Au-delà de {fmt(ok['rayon_nm'].max(), 0)} milles, les zones ferment tous les passages du réseau "
                   "(grille limitée à 36°N).")
    with c2:
        st.markdown("**③ Le poids du charbon (γ)**")
        fig = go.Figure(go.Scatter(
            x=sc["gamma"], y=sc["charbon_t"], mode="lines+markers", line=dict(color="#F4D35E", width=2, shape="hv"),
            marker=dict(size=8), customdata=sc[["T_h", "v_moy"]],
            hovertemplate="γ = %{x}<br>%{y:,.0f} t de charbon<br>%{customdata[0]:.1f} h · vitesse moy. "
                          "%{customdata[1]:.1f} nœuds<extra></extra>"))
        for _, r in sc.drop_duplicates(["T_h", "charbon_t"]).iterrows():   # durée écrite là où la route change
            fig.add_annotation(x=r["gamma"], y=r["charbon_t"], text=f"{fmt(r['T_h'], 0)} h", showarrow=False,
                               yshift=14, font=dict(color="#E3ECF5", size=11))
        fig.update_layout(separators=", ")
        axes(plotly_nuit(fig, 280), "charbon (t)", rangemode="tozero")
        fig.update_xaxes(title="γ (poids du charbon)")
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        g_lent = sc.loc[sc["v_moy"] < 21.95, "gamma"].min()
        st.caption(f"Chiffres au-dessus des points : durée de la traversée. α et β gardent le rapport 9 : 1 de B1. "
                   f"À partir de γ = {fmt(g_lent)}, le solveur choisit de ralentir (20 puis 18 nœuds) : "
                   "moins de charbon, mais beaucoup plus d'heures de mer. "
                   "Loi cubique de la consommation : hypothèse (M).")

# ---------------------------------------------------------------- 4. face au poster
with t4:
    p = df.dropna(subset=["T_h_poster"])
    fig = go.Figure()
    for _, r in p.iterrows():
        fig.add_trace(go.Scatter(x=[r["T_h_poster"], r["T_h"]], y=[r["etiquette"]] * 2, mode="lines",
                                 line=dict(color=GRILLE.replace("0.08", "0.3"), width=3), hoverinfo="skip",
                                 showlegend=False))
    fig.add_trace(go.Scatter(x=p["T_h_poster"], y=p["etiquette"], mode="markers", name="Poster (résultats préliminaires)",
                             marker=dict(size=12, color="rgba(0,0,0,0)", line=dict(color="#E3ECF5", width=2)),
                             hovertemplate="poster : %{x:.1f} h<extra></extra>"))
    fig.add_trace(go.Scatter(x=p["T_h"], y=p["etiquette"], mode="markers", name="Ce modèle (OR-Tools, réseau Neo4j)",
                             marker=dict(size=12, color=[COULEURS[i] for i in p["id"]]),
                             hovertemplate="ce modèle : %{x:.1f} h<extra></extra>"))
    fig.update_layout(legend=dict(orientation="h", y=1.12, x=0), separators=", ")
    axes(plotly_nuit(fig, 280), "")
    fig.update_xaxes(title="durée (h)", showgrid=True, gridcolor=GRILLE)
    fig.update_yaxes(autorange="reversed", showgrid=False)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    v = p[["etiquette", "T_h", "T_h_poster", "R", "R_poster", "marge_nm", "marge_nm_poster"]].copy()
    v.insert(3, "Écart durée (h)", v["T_h"] - v["T_h_poster"])
    st.dataframe(v.rename(columns={"etiquette": "Route", "T_h": "Durée (h)", "T_h_poster": "Durée poster (h)",
                                   "R": "Exposition", "R_poster": "Exposition poster", "marge_nm": "Marge (milles)",
                                   "marge_nm_poster": "Marge poster (milles)"}).round(1),
                 hide_index=True, width="stretch")
    st.markdown(
        f"- **Les durées sont reproduites à {fmt(ecart_poster)} h près** sur une traversée de 130 à 150 h.\n"
        "- **Les expositions de B1, B3 et B2 sont plus basses que sur le poster** : le poster ajoutait un risque de fond "
        "« Grands Bancs en avril » dont la forme n'est pas connue (hypothèse M8), absent ici.\n"
        "- **C1 = B1 dans notre réseau** : 950 arcs reconstruits au lieu des 1 191 du poster, dont la règle de "
        "construction n'est pas connue (hypothèse M9).\n"
        "- Le classement des stratégies est le même : plus β est grand, plus la route est longue et moins elle est exposée.")

note("Toutes les routes calculées sont des résultats de modèle (S), pas ce qu'a fait le Titanic. La route prévue "
     "de 1912 est évaluée sans être optimisée ; le Titanic a sombré avant d'atteindre New York. Charbon et CO₂ "
     "reposent sur des hypothèses (M) : 30 t/h à 22 nœuds, loi cubique, 2,44 t de CO₂ par tonne de charbon (GIEC 2006).")
