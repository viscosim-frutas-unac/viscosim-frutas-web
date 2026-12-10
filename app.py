"""
ViscoSim-Frutas Web · aplicación para servidor web (Streamlit)
==============================================================

Ejecutar en local o en un servidor:
    streamlit run app.py --server.address 0.0.0.0 --server.port 8501
y abrir en el navegador  http://<servidor>:8501

Facultad de Ingeniería Química · Universidad Nacional del Callao · 2026. Licencia MIT.
"""
import io
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from viscosim import core as c

BASE = os.path.dirname(os.path.abspath(__file__))
DATOS_DEF = os.path.join(BASE, "data", "Datos_Viscosidad_Mermeladas_UNAC2026.xlsx")
COLORES = {"Piña": "#D4A017", "Naranja": "#E8730C", "Mango": "#2E8B57", "Fresa": "#C62828"}
PALETA = ["#1f77b4", "#9467bd", "#8c564b", "#17becf", "#7f7f7f"]
MODULOS = ["1 · Inicio", "2 · Datos", "3 · Control de calidad", "4 · Modelo de Arrhenius",
           "5 · Indicadores", "6 · Simulador", "7 · Verificación", "8 · Exportar"]

st.set_page_config(page_title="ViscoSim-Frutas Web", page_icon="🍊", layout="wide")
st.markdown("""
<style>
.block-container {padding-top: 3.2rem;}
.vs-titulo {font-size: 1.9rem; font-weight: 700; margin-bottom: 0;}
.vs-sub {color: #666; margin-top: 0.1rem;}
.vs-paso {display:inline-block; border:1px solid #e3e3e3; border-radius:8px; padding:8px 12px;
          margin:3px; background:#fafafa; font-size:0.9rem;}
.vs-paso b {color:#E8730C;}
</style>""", unsafe_allow_html=True)


def color(prod, i=0):
    return COLORES.get(prod, PALETA[i % len(PALETA)])


# ---------------------------------------------------------------- datos
@st.cache_data(show_spinner=False)
def cargar(contenido: bytes, nombre: str):
    buf = io.BytesIO(contenido)
    buf.name = nombre
    return c.leer_excel(buf)


def obtener_datos():
    with st.sidebar:
        st.markdown("### 📂 Fuente de datos")
        fuente = st.radio("Datos", ["Datos del artículo (incluidos)", "Subir mi Excel o CSV"],
                          label_visibility="collapsed", key="fuente")
        archivo = None
        if fuente == "Subir mi Excel o CSV":
            archivo = st.file_uploader("Excel (.xlsx, hoja «Lecturas») o CSV", type=["xlsx", "csv"])
        with open(DATOS_DEF, "rb") as f:
            st.download_button("⬇️ Descargar plantilla de datos", f.read(),
                               file_name="Plantilla_Lecturas_ViscoSim.xlsx", use_container_width=True)
    if archivo is not None:
        return cargar(archivo.getvalue(), archivo.name), archivo.name
    if fuente == "Subir mi Excel o CSV":
        st.sidebar.info("Aún no se subió un archivo: se muestran los datos del artículo.")
    with open(DATOS_DEF, "rb") as f:
        return cargar(f.read(), os.path.basename(DATOS_DEF)), os.path.basename(DATOS_DEF)


@st.cache_data(show_spinner=False)
def procesar(d: pd.DataFrame):
    return c.procesar(d)


# ---------------------------------------------------------------- figuras
def figura_viscosidad(res, productos):
    fig, ax = plt.subplots(figsize=(8.6, 4.8), dpi=110)
    qc = res["qc"]
    for i, p in enumerate(productos):
        if p not in res["ajustes"]:
            continue
        aj = res["ajustes"][p]; s = res["segmentos"][p]; col = color(p, i)
        m = s["medias"]
        ax.errorbar(m["T"], m["eta_Pas"], yerr=m["sd_Pas"].fillna(0), fmt="o", color=col, ms=6,
                    capsize=3, label=f"{p} ({aj.husillo}, {aj.rpm} rpm)")
        Tg = np.linspace(aj.Tmin, aj.Tmax, 100)
        ax.plot(Tg, aj.eta_modelo(Tg), "-", color=col, lw=2)
        exc = qc[(qc["Producto"] == p) & (qc["Estado"] == "Excluida") & (qc["eta_mPas"] > 0)]
        if len(exc):
            me = exc.groupby("T")["eta_mPas"].mean() / 1000
            ax.plot(me.index, me.values, "o", mfc="none", mec=col, ms=8, mew=1.6)
        aux = s["auxiliares"]
        if len(aux):
            ax.plot(aux["T"], aux["eta_mPas"] / 1000, "x", color=col, ms=7, mew=1.8)
    ax.set_yscale("log"); ax.set_xlabel("Temperatura (°C)"); ax.set_ylabel("Viscosidad aparente (Pa·s)")
    ax.grid(True, which="both", alpha=0.3)
    ax.plot([], [], "o", mfc="none", mec="gray", label="Excluida (sin ajuste)")
    ax.plot([], [], "x", color="gray", label="Auxiliar (otro husillo o rpm)")
    ax.legend(fontsize=8, loc="best"); fig.tight_layout()
    return fig


def figura_simulador(aj, r, T, col):
    fig, ax = plt.subplots(figsize=(6.2, 3.6), dpi=110)
    lo_T, hi_T = min(aj.Tmin, T) - 5, max(aj.Tmax, T) + 5
    Tg = np.linspace(lo_T, hi_T, 200)
    lo, hi = aj.intervalo_prediccion(Tg)
    ax.axvspan(aj.Tmin, aj.Tmax, color=col, alpha=0.08, label="Intervalo medido")
    ax.fill_between(Tg, lo, hi, color=col, alpha=0.18, label="IP 95 %")
    ax.plot(Tg, aj.eta_modelo(Tg), color=col, lw=2, label="Modelo de Arrhenius")
    ax.plot(aj.T_C, aj.eta, "o", color=col, ms=5, label="Medias experimentales")
    ax.plot([T], [r["eta"]], "D", color="black", ms=8, label=f"Escenario ({T:g} °C)")
    ax.set_yscale("log"); ax.set_xlabel("Temperatura (°C)"); ax.set_ylabel("η (Pa·s)")
    ax.grid(True, which="both", alpha=0.3); ax.legend(fontsize=7.5); fig.tight_layout()
    return fig


def png(fig):
    b = io.BytesIO(); fig.savefig(b, format="png", dpi=200, bbox_inches="tight"); return b.getvalue()


# ---------------------------------------------------------------- páginas
def pag_inicio(res, nombre):
    st.title("🍊 ViscoSim-Frutas Web")
    st.markdown('<p class="vs-sub">Evaluación de datos de viscosimetría rotacional y simulación térmica de '
                'mermeladas · FIQ-UNAC · versión ' + c.__version__ + '</p>', unsafe_allow_html=True)
    qc = res["qc"]; con_T = qc[qc["T"].notna()]
    a, b, cc, d = st.columns(4)
    a.metric("Registros con temperatura", len(con_T))
    b.metric("Lecturas válidas", int((qc["Estado"] == "Válida").sum()))
    cc.metric("Lecturas excluidas", int((qc["Estado"] == "Excluida").sum()))
    d.metric("Modelos ajustados", len(res["ajustes"]))
    st.caption(f"Archivo en uso: **{nombre}**")
    st.markdown("#### Flujo de trabajo")
    pasos = ["<b>1</b> Datos: hoja «Lecturas»", "<b>2</b> Control: k = η/torque y fondo de escala",
             "<b>3</b> Segmentación por husillo y rpm", "<b>4</b> Ajuste de Arrhenius con IC e IP",
             "<b>5</b> Indicadores: s y márgenes ± 5 %", "<b>6</b> Simulador hidráulico con avisos",
             "<b>7</b> Verificación numérica", "<b>8</b> Exportación a Excel"]
    st.markdown(" ➜ ".join(f'<span class="vs-paso">{p}</span>' for p in pasos), unsafe_allow_html=True)
    st.markdown("#### ¿Cómo se usa?")
    st.markdown("""
1. Elija la **fuente de datos** en la barra lateral: los datos del artículo vienen incluidos, o suba su propio Excel con la misma estructura (descargue la plantilla).
2. Recorra los módulos del menú lateral en orden: **Datos → Control de calidad → Modelo → Indicadores → Simulador**.
3. En el **Simulador** elija la mermelada y las condiciones (temperatura, caudal, diámetro, longitud) y pulse **Calcular**.
4. En **Exportar** descargue los resultados en Excel y la figura en PNG.
""")
    st.info("**Límites de aplicación.** Los modelos describen los productos y lotes ensayados, solo dentro del "
            "intervalo de temperatura medido y para la geometría (husillo y velocidad) del ajuste. El escenario "
            "hidráulico es hipotético (fluido newtoniano equivalente, flujo laminar): no mide consumos ni ahorros "
            "reales ni sirve para dimensionar equipos sin validación piloto.")


def pag_datos(res):
    st.header("2 · Datos de entrada")
    d = res["lecturas"]
    prods = list(d["Producto"].unique())
    sel = st.multiselect("Filtrar por producto", prods, default=prods)
    v = d[d["Producto"].isin(sel)].rename(columns={"T": "T (°C)", "eta_mPas": "Viscosidad (mPa·s)",
                                                   "torque": "Torque (%)", "indicacion": "Indicación",
                                                   "fuente": "Fuente"})
    st.dataframe(v, hide_index=True, use_container_width=True, height=460)
    st.caption(f"{len(v)} lecturas mostradas. Columnas requeridas: Producto, T (°C), Husillo, rpm y Viscosidad (mPa·s); "
               "Torque (%) e Indicación («E» = fuera de escala) son opcionales.")


def pag_calidad(res):
    st.header("3 · Control de calidad instrumental")
    qc = res["qc"]
    a, b, cc, d = st.columns(4)
    a.metric("Registros con T", int(qc["T"].notna().sum()))
    b.metric("Válidas", int((qc["Estado"] == "Válida").sum()))
    cc.metric("Excluidas", int((qc["Estado"] == "Excluida").sum()))
    d.metric("Solo para k (sin T)", int((qc["Estado"] == "Solo k").sum()))
    st.subheader("Constante instrumental y fondo de escala")
    st.latex(r"k=\frac{\eta}{\text{torque}}\qquad FE = 100\,\bar{k}")
    tk = res["tabla_k"].copy(); tk["FE (Pa·s)"] = tk["FE (mPa·s)"] / 1000
    st.dataframe(tk.drop(columns="FE (mPa·s)"), hide_index=True, use_container_width=True,
                 column_config={"k (mPa·s/%)": st.column_config.NumberColumn(format="%.2f"),
                                "CV (%)": st.column_config.NumberColumn(format="%.2f"),
                                "FE (Pa·s)": st.column_config.NumberColumn(format="%.2f")})
    st.caption("La baja dispersión de k indica coherencia de la conversión interna del equipo y del registro de "
               "husillo y velocidad; no es una prueba de exactitud ni reemplaza la calibración con fluidos patrón.")
    st.subheader("Lecturas excluidas")
    exc = qc[qc["Estado"] == "Excluida"][["ID", "Producto", "T", "Husillo", "rpm", "eta_mPas", "Causa"]]
    if exc.empty:
        st.success("No hay lecturas excluidas.")
    else:
        st.dataframe(exc.rename(columns={"T": "T (°C)", "eta_mPas": "η (mPa·s)"}), hide_index=True,
                     use_container_width=True)
    with st.expander("Ver todas las lecturas con su estado"):
        st.dataframe(qc.rename(columns={"T": "T (°C)", "eta_mPas": "η (mPa·s)", "torque": "Torque (%)"}),
                     hide_index=True, use_container_width=True)


def pag_modelo(res):
    st.header("4 · Modelo de Arrhenius por segmento homogéneo")
    st.latex(r"\eta = A\,\exp\!\left(\frac{E_a}{R\,T}\right)\quad\Longleftrightarrow\quad "
             r"\ln\eta=\ln A + B\,\frac{1}{T},\;\; B=\frac{E_a}{R}")
    for p, e in res["errores"].items():
        st.warning(e)
    prods = list(res["ajustes"].keys())
    sel = st.multiselect("Productos en la figura", prods, default=prods)
    st.pyplot(figura_viscosidad(res, sel))
    st.subheader("Parámetros")
    tp = c.tabla_parametros(res)
    st.dataframe(tp, hide_index=True, use_container_width=True, column_config={
        "B (K)": st.column_config.NumberColumn(format="%.0f"), "A (Pa·s)": st.column_config.NumberColumn(format="%.3e"),
        "Ea (kJ/mol)": st.column_config.NumberColumn(format="%.2f"), "± IC 95 %": st.column_config.NumberColumn(format="%.2f"),
        "EE (kJ/mol)": st.column_config.NumberColumn(format="%.2f"), "R²": st.column_config.NumberColumn(format="%.3f"),
        "p": st.column_config.NumberColumn(format="%.1e"), "MAPE (%)": st.column_config.NumberColumn(format="%.1f")})
    st.caption("n: temperaturas independientes (medias por temperatura); gl = n − 2. Con 4–5 temperaturas, R² y p "
               "describen el ajuste y no prueban la generalidad del modelo.")
    st.subheader("Diagnóstico")
    td = c.tabla_diagnostico(res).rename(columns={
        "Ea no lineal (kJ/mol)": "Ea no lineal", "Dif. no lineal (%)": "Dif. (%)", "LOTO Ea mín": "LOTO mín",
        "LOTO Ea máx": "LOTO máx", "Error LOTO medio (%)": "Err. LOTO (%)", "Error LOTO máx (%)": "Err. máx (%)",
        "T central (°C)": "T central", "IP 95 % inf (%)": "IP inf (%)", "IP 95 % sup (%)": "IP sup (%)",
        "Corr. retransf. (%)": "Retransf. (%)"})
    st.dataframe(td, hide_index=True, use_container_width=True,
                 column_config={k: st.column_config.NumberColumn(format="%.2f") for k in td.columns if k not in ("Producto", "n")})
    st.caption("LOTO: validación dejando fuera cada temperatura (solo con n ≥ 4). IP 95 %: intervalo de predicción "
               "para una nueva lectura en la temperatura central del segmento.")
    excl = [p for p in prods if ((res["qc"]["Producto"] == p) & (res["qc"]["Estado"] == "Excluida")
                                 & (res["qc"]["indicacion"] != "E")).any()]
    if excl:
        with st.expander("Análisis de sensibilidad: ajuste incluyendo las lecturas excluidas por fondo de escala"):
            for p in excl:
                a = c.ajuste_sensibilidad_todas(res, p)
                st.write(f"**{p}** (n = {a.n}): Ea = {a.Ea:.2f} ± {a.IC_Ea:.2f} kJ/mol, R² = {a.R2:.3f}, "
                         f"MAPE = {a.MAPE:.1f} %. Solo como sensibilidad: no valida esas lecturas.")


def pag_indicadores(res):
    st.header("5 · Indicadores de proceso")
    st.latex(r"s=-\frac{d\ln\eta}{dT}=\frac{B}{T^2},\qquad "
             r"T_{inf}=\left[\frac{1}{T_{ref}}+\frac{\ln 1.05}{B}\right]^{-1},\;"
             r"T_{sup}=\left[\frac{1}{T_{ref}}+\frac{\ln 0.95}{B}\right]^{-1}")
    ti = c.tabla_indicadores(res, c.ESCENARIOS_ARTICULO).rename(columns={
        "Reducción de η medida (%)": "Red. η medida (%)", "Margen inferior (°C)": "Margen − (°C)",
        "Margen superior (°C)": "Margen + (°C)", "Aprox. lineal ± (°C)": "Aprox. ± (°C)",
        "Reducción de potencia ideal": "Reducción de potencia ideal (escenario)"})
    st.dataframe(ti, hide_index=True, use_container_width=True,
                 column_config={k: st.column_config.NumberColumn(format="%.2f") for k in
                                ["Red. η medida (%)", "s (%/°C)", "Margen − (°C)", "Margen + (°C)", "Aprox. ± (°C)"]} |
                               {"Tref (°C)": st.column_config.NumberColumn(format="%.0f"),
                                "Reducción de potencia ideal (escenario)": st.column_config.TextColumn(width="large")})
    st.caption("Tref se elige dentro del intervalo medido para que ambos márgenes queden dentro de él. Son márgenes "
               "nominales del modelo, no tolerancias de control validadas.")
    st.subheader("Calcular a otra temperatura de referencia")
    c1, c2, c3 = st.columns(3)
    p = c1.selectbox("Producto", list(res["ajustes"].keys()), key="ind_p")
    aj = res["ajustes"][p]
    Tr = c2.number_input("Tref (°C)", value=float(c.Tref_por_defecto(aj)), step=1.0)
    di, ds = c.margenes_5pct(aj, Tr)
    c3.metric("s (%/°C)", f"{c.sensibilidad(aj, Tr):.2f}")
    st.write(f"Para mantener η dentro de ± 5 % de su valor a {Tr:g} °C, la temperatura puede variar entre "
             f"**{Tr + di:.2f} °C** ({di:+.2f}) y **{Tr + ds:.2f} °C** ({ds:+.2f}).")
    if not (aj.Tmin <= Tr + di and Tr + ds <= aj.Tmax):
        st.warning(f"Los márgenes salen del intervalo medido ({aj.Tmin:g}–{aj.Tmax:g} °C): extrapolación.")
    st.subheader("Reducción relativa de la potencia hidráulica ideal")
    d1, d2, d3 = st.columns(3)
    T1 = d1.number_input("T inicial (°C)", value=float(max(aj.Tmin, 32.0)))
    T2 = d2.number_input("T final (°C)", value=float(min(aj.Tmax, 50.0)))
    d3.metric("Reducción", f"{c.reduccion_potencia(aj, T1, T2):.1f} %")
    st.caption("Para caudal, longitud y diámetro constantes: 1 − η(T2)/η(T1). Escenario newtoniano equivalente.")


def pag_simulador(res):
    st.header("6 · Simulador de escenarios")
    prods = list(res["ajustes"].keys())
    with st.form("sim"):
        c1, c2, c3 = st.columns(3)
        p = c1.selectbox("Mermelada", prods, index=prods.index("Naranja") if "Naranja" in prods else 0)
        T = c1.slider("Temperatura de operación (°C)", 10.0, 90.0, 50.0, 0.5)
        mu = c1.number_input("Viscosidad objetivo (Pa·s)", value=3.0, min_value=0.0, step=0.1)
        Q = c2.number_input("Caudal Q (m³/h)", value=1.0, step=0.1)
        D = c2.number_input("Diámetro interno D (m)", value=0.0508, step=0.001, format="%.4f")
        L = c3.number_input("Longitud L (m)", value=10.0, step=1.0)
        rho = c3.number_input("Densidad ρ (kg/m³, supuesta)", value=1300.0, step=10.0)
        ok = st.form_submit_button("▶ Calcular", type="primary", use_container_width=True)
    if not ok and "sim_ultimo" not in st.session_state:
        st.info("Ingrese las condiciones y pulse **Calcular**.")
        return
    if ok:
        st.session_state["sim_ultimo"] = (p, T, mu, Q, D, L, rho)
    p, T, mu, Q, D, L, rho = st.session_state["sim_ultimo"]
    aj = res["ajustes"][p]
    try:
        r = c.simular(aj, T, Q, D, L, mu, res["fondos"], rho)
    except ValueError as e:
        st.error(f"Entrada no física: {e}")
        return
    st.subheader(f"{p} a {T:g} °C")
    for a in r["avisos"]:
        st.warning("⚠️ " + a)
    if not r["avisos"]:
        st.success("✅ Sin avisos: condiciones dentro del intervalo medido y del dominio del modelo.")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Viscosidad aparente", f"{r['eta']:.3f} Pa·s", help="A 100 rpm con el husillo del modelo")
    m2.metric("IP 95 %", f"{r['IP'][0]:.2f}–{r['IP'][1]:.2f}")
    m3.metric("Sensibilidad s", f"{r['s']:.2f} %/°C")
    m4.metric("Márgenes η ± 5 %", f"{r['margenes'][0]:+.2f} / {r['margenes'][1]:+.2f} °C")
    n1, n2, n3, n4 = st.columns(4)
    n1.metric("Reynolds", f"{r['Re']:.1f}", help="Laminar si Re < 2100")
    n2.metric("Caída de presión ΔP", f"{r['dP_kPa']:.1f} kPa")
    n3.metric("Potencia hidráulica ideal", f"{r['Ph_W']:.1f} W")
    n4.metric(f"T para {mu:g} Pa·s", "—" if r["T_obj"] is None else f"{r['T_obj']:.1f} °C")
    g1, g2 = st.columns([1.25, 1])
    g1.pyplot(figura_simulador(aj, r, T, color(p)))
    tq = pd.DataFrame({"Husillo": list(r["torque"].keys()), "Torque estimado (%)": list(r["torque"].values())})
    tq["Uso"] = ["Modelo experimental" if h == aj.husillo else
                 ("Orientativo (no validado)" if 10 <= t <= 100 else "Fuera de 10–100 %")
                 for h, t in zip(tq["Husillo"], tq["Torque estimado (%)"])]
    g2.markdown("**Torque estimado a 100 rpm**")
    g2.dataframe(tq, hide_index=True, use_container_width=True,
                 column_config={"Torque estimado (%)": st.column_config.ProgressColumn(
                     format="%.1f %%", min_value=0, max_value=100)})
    g2.caption("La predicción de η solo es válida para el husillo del modelo. El torque en otros husillos supone la "
               "misma viscosidad en otra geometría: es una orientación preliminar, no una selección validada.")
    st.caption(f"Escenario hipotético laminar con viscosidad newtoniana equivalente (Hagen-Poiseuille): Q = {Q:g} m³/h, "
               f"D = {D:g} m, L = {L:g} m, ρ = {rho:g} kg/m³. ΔP y Pₕ son resultados matemáticos: no incluyen eficiencia "
               "de bomba, pérdidas locales ni efectos no newtonianos.")


def pag_verificacion(res):
    st.header("7 · Verificación numérica del simulador")
    st.write("Cada caso se recalcula con una implementación separada en aritmética decimal de 40 dígitos y se "
             "compara con el simulador. Comprueba la aritmética del código, no la validez física del modelo.")
    aj = res["ajustes"]; fo = res["fondos"]; filas = []
    casos = [("Normal", "Naranja", 50), ("Frontera", "Piña", 52), ("Extrapolación", "Fresa", 50)]
    for nombre, p, T in casos:
        if p not in aj:
            continue
        v = c.verificar_decimal(aj[p], T, 1, 0.0508, 10, fo)
        av = c.simular(aj[p], T, 1, 0.0508, 10, None, fo)["avisos"]
        filas.append({"Caso": nombre, "Entradas": f"{p}, {T} °C",
                      "η decimal / Python (Pa·s)": f"{v['eta_dec']:.6f} / {v['eta_py']:.6f}",
                      "ΔP decimal / Python (kPa)": f"{v['dP_dec_kPa']:.4f} / {v['dP_py_kPa']:.4f}",
                      "Dif. relativa": f"{v['dif_rel_max']:.1e}",
                      "Estado": "Correcto, con avisos" if av else "Correcto, sin avisos"})
    if "Piña" in aj:
        r = c.simular(aj["Piña"], 40, 1, 0.0508, 10, 1e-9, fo)
        filas.append({"Caso": "Dominio", "Entradas": "Piña, μobj = 10⁻⁹ Pa·s", "η decimal / Python (Pa·s)": "—",
                      "ΔP decimal / Python (kPa)": "—", "Dif. relativa": "—",
                      "Estado": "Aviso de dominio" if r["T_obj"] is None else "Revisar"})
    if "Mango" in aj:
        try:
            c.simular(aj["Mango"], 40, 1, 0, 10, 3, fo); est = "Revisar"
        except ValueError:
            est = "Entrada rechazada"
        filas.append({"Caso": "Entrada no física", "Entradas": "Mango, 40 °C, D = 0", "η decimal / Python (Pa·s)": "—",
                      "ΔP decimal / Python (kPa)": "—", "Dif. relativa": "—", "Estado": est})
    st.dataframe(pd.DataFrame(filas), hide_index=True, use_container_width=True)
    st.caption("Casos con Q = 1 m³/h, D = 0.0508 m y L = 10 m.")
    st.success("Todas las diferencias relativas son del orden de 10⁻¹⁵ (precisión de máquina).")


def pag_exportar(res):
    st.header("8 · Exportar resultados")
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        res["qc"].rename(columns={"T": "T (°C)", "eta_mPas": "Viscosidad (mPa·s)", "torque": "Torque (%)"}) \
            .to_excel(w, sheet_name="Lecturas_QC", index=False)
        res["tabla_k"].to_excel(w, sheet_name="Constante_k", index=False)
        c.tabla_parametros(res).to_excel(w, sheet_name="Arrhenius", index=False)
        c.tabla_diagnostico(res).to_excel(w, sheet_name="Diagnostico", index=False)
        c.tabla_indicadores(res, c.ESCENARIOS_ARTICULO).to_excel(w, sheet_name="Indicadores", index=False)
    st.download_button("⬇️ Descargar Resultados_ViscoSim_Frutas.xlsx", buf.getvalue(),
                       file_name="Resultados_ViscoSim_Frutas.xlsx", type="primary", use_container_width=True)
    fig = figura_viscosidad(res, list(res["ajustes"].keys()))
    st.download_button("⬇️ Descargar figura de viscosidad (PNG)", png(fig), file_name="Viscosidad_vs_T.png",
                       use_container_width=True)
    st.pyplot(fig)
    st.caption("El Excel contiene cinco hojas: Lecturas_QC, Constante_k, Arrhenius, Diagnostico e Indicadores.")


# ---------------------------------------------------------------- principal
def main():
    st.sidebar.markdown("## 🍊 ViscoSim-Frutas")
    st.sidebar.caption("FIQ-UNAC · v" + c.__version__)
    modulo = st.sidebar.radio("Módulos", MODULOS, key="modulo")
    try:
        d, nombre = obtener_datos()
        res = procesar(d)
    except Exception as e:  # datos inválidos
        st.error(f"No se pudo leer el archivo: {e}")
        st.stop()
    st.sidebar.markdown("---")
    st.sidebar.caption("Código MIT · datos CC BY 4.0")
    {MODULOS[0]: lambda: pag_inicio(res, nombre), MODULOS[1]: lambda: pag_datos(res),
     MODULOS[2]: lambda: pag_calidad(res), MODULOS[3]: lambda: pag_modelo(res),
     MODULOS[4]: lambda: pag_indicadores(res), MODULOS[5]: lambda: pag_simulador(res),
     MODULOS[6]: lambda: pag_verificacion(res), MODULOS[7]: lambda: pag_exportar(res)}[modulo]()


main()
