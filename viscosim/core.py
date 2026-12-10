"""
ViscoSim-Frutas · núcleo de cálculo
===================================

Funciones puras (sin interfaz) que implementan el procedimiento del artículo
«ViscoSim-Frutas: evaluación de datos de viscosimetría rotacional y simulación
térmica de mermeladas comerciales» (FIQ-UNAC, 2026):

1. Lectura y validación de la hoja «Lecturas».
2. Constante instrumental k = η/torque y fondo de escala reconstruido FE = 100·k̄.
3. Control de elegibilidad (lecturas «E» y lecturas por encima del fondo de escala).
4. Segmentación por producto, husillo y velocidad; medias por temperatura.
5. Ajuste de Arrhenius (MCO en escala logarítmica), IC 95 %, IP 95 %, R², p, MAPE.
6. Diagnósticos: regresión no lineal y validación dejando fuera cada temperatura (LOTO).
7. Indicadores: sensibilidad térmica s y márgenes exactos para η ± 5 %.
8. Escenario hidráulico hipotético (Hagen-Poiseuille) y avisos de extrapolación.
9. Verificación numérica frente a un cálculo analítico independiente (decimal, 40 dígitos).

Licencia: MIT.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from decimal import Decimal, getcontext

import numpy as np
import pandas as pd
from scipy import optimize, stats

__version__ = "2.0.0"

R_GAS = 8.314            # J/(mol·K)
K0 = 273.15              # conversión °C → K
DENSIDAD_DEF = 1300.0    # kg/m³ (supuesta; solo afecta a Re)
ORDEN_HUSILLOS = ["R1", "R2", "R3", "R4", "R5", "R6", "R7"]

# --------------------------------------------------------------------------
# 1. Lectura de datos
# --------------------------------------------------------------------------
_SINONIMOS = {
    "id": "ID",
    "producto": "Producto", "mermelada": "Producto", "fruta": "Producto",
    "t (°c)": "T", "t(°c)": "T", "t": "T", "temperatura": "T", "temperatura (°c)": "T", "t_c": "T",
    "husillo": "Husillo", "spindle": "Husillo",
    "rpm": "rpm", "velocidad": "rpm", "velocidad (rpm)": "rpm",
    "viscosidad (mpa·s)": "eta_mPas", "viscosidad (mpa.s)": "eta_mPas", "viscosidad": "eta_mPas",
    "eta (mpa·s)": "eta_mPas", "eta_mpas": "eta_mPas", "η (mpa·s)": "eta_mPas",
    "torque (%)": "torque", "torque": "torque", "torque_pct": "torque",
    "indicación": "indicacion", "indicacion": "indicacion",
    "fuente": "fuente", "observación": "fuente",
}
COLUMNAS_REQUERIDAS = ["Producto", "T", "Husillo", "rpm", "eta_mPas"]


def normalizar_lecturas(df: pd.DataFrame) -> pd.DataFrame:
    """Renombra columnas a nombres internos y tipifica los valores.

    Acepta los encabezados de la plantilla (p. ej. «T (°C)», «Viscosidad (mPa·s)»)
    y sinónimos frecuentes. Lanza ValueError si falta una columna requerida.
    """
    mapa = {}
    for c in df.columns:
        clave = str(c).strip().lower()
        if clave in _SINONIMOS:
            mapa[c] = _SINONIMOS[clave]
    d = df.rename(columns=mapa).copy()
    faltan = [c for c in COLUMNAS_REQUERIDAS if c not in d.columns]
    if faltan:
        raise ValueError("Faltan columnas requeridas en la hoja «Lecturas»: " + ", ".join(faltan))
    if "ID" not in d.columns:
        d.insert(0, "ID", range(1, len(d) + 1))
    for c in ("torque", "indicacion", "fuente"):
        if c not in d.columns:
            d[c] = np.nan if c == "torque" else ""
    d["Producto"] = d["Producto"].astype(str).str.strip()
    d["Husillo"] = d["Husillo"].astype(str).str.strip().str.upper()
    d["indicacion"] = d["indicacion"].fillna("").astype(str).str.strip().str.upper()
    # Un «E» escrito en la columna de viscosidad también se interpreta como fuera de escala.
    eta_txt = d["eta_mPas"].astype(str).str.strip().str.upper()
    d.loc[eta_txt == "E", "indicacion"] = "E"
    for c in ("T", "rpm", "eta_mPas", "torque"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["fuente"] = d["fuente"].fillna("").astype(str)
    return d[["ID", "Producto", "T", "Husillo", "rpm", "eta_mPas", "torque", "indicacion", "fuente"]]


def leer_excel(ruta_o_buffer, hoja: str = "Lecturas") -> pd.DataFrame:
    """Lee la hoja «Lecturas» de un Excel (o un CSV) y la normaliza."""
    nombre = getattr(ruta_o_buffer, "name", str(ruta_o_buffer)).lower()
    if nombre.endswith(".csv"):
        df = pd.read_csv(ruta_o_buffer)
    else:
        xls = pd.ExcelFile(ruta_o_buffer)
        if hoja not in xls.sheet_names:
            raise ValueError(f"El archivo no contiene la hoja «{hoja}». Hojas encontradas: {', '.join(xls.sheet_names)}")
        df = pd.read_excel(xls, hoja)
    return normalizar_lecturas(df)


# --------------------------------------------------------------------------
# 2. Constante instrumental y fondo de escala
# --------------------------------------------------------------------------
def constante_instrumental(d: pd.DataFrame) -> pd.DataFrame:
    """k = η/torque por husillo y velocidad (solo lecturas con η y torque > 0)."""
    m = d[(d["eta_mPas"] > 0) & (d["torque"] > 0) & (d["indicacion"] != "E")].copy()
    m["k"] = m["eta_mPas"] / m["torque"]
    filas = []
    for (h, rpm), g in m.groupby(["Husillo", "rpm"]):
        k = g["k"].to_numpy()
        cv = float(np.std(k, ddof=1) / np.mean(k) * 100) if len(k) > 1 else np.nan
        filas.append({"Husillo": h, "rpm": int(rpm), "n": len(k), "k (mPa·s/%)": float(np.mean(k)),
                      "CV (%)": cv, "FE (mPa·s)": float(100 * np.mean(k))})
    t = pd.DataFrame(filas)
    if t.empty:
        return t
    t["_o"] = t["Husillo"].map(lambda h: ORDEN_HUSILLOS.index(h) if h in ORDEN_HUSILLOS else 99)
    return t.sort_values(["_o", "rpm"], ascending=[True, False]).drop(columns="_o").reset_index(drop=True)


def fondos_100rpm(tabla_k: pd.DataFrame) -> dict:
    """Fondo de escala (Pa·s) a 100 rpm por husillo. Completa los husillos sin dato a 100 rpm
    a partir de otra velocidad (FE ∝ 1/rpm)."""
    fe = {}
    for _, r in tabla_k.iterrows():
        fe100 = r["FE (mPa·s)"] * r["rpm"] / 100.0 / 1000.0
        if r["rpm"] == 100 or r["Husillo"] not in fe:
            fe[r["Husillo"]] = fe100
    return dict(sorted(fe.items(), key=lambda kv: ORDEN_HUSILLOS.index(kv[0]) if kv[0] in ORDEN_HUSILLOS else 99))


# --------------------------------------------------------------------------
# 3. Control de elegibilidad
# --------------------------------------------------------------------------
def control_calidad(d: pd.DataFrame, tabla_k: pd.DataFrame) -> pd.DataFrame:
    """Clasifica cada lectura: Válida / Excluida / Solo k, con su causa."""
    fe = {(r["Husillo"], r["rpm"]): r["FE (mPa·s)"] for _, r in tabla_k.iterrows()}
    estado, causa = [], []
    for _, r in d.iterrows():
        if r["indicacion"] == "E":
            estado.append("Excluida"); causa.append("El equipo indicó «E» (fuera de escala)")
        elif pd.isna(r["T"]):
            estado.append("Solo k"); causa.append("Sin temperatura: solo para la constante instrumental")
        elif pd.isna(r["eta_mPas"]) or r["eta_mPas"] <= 0:
            estado.append("Excluida"); causa.append("Viscosidad vacía o no positiva")
        elif (r["Husillo"], r["rpm"]) in fe and r["eta_mPas"] > fe[(r["Husillo"], r["rpm"])]:
            estado.append("Excluida")
            causa.append(f"Supera el fondo de escala reconstruido de {r['Husillo']} a {int(r['rpm'])} rpm "
                         f"({fe[(r['Husillo'], r['rpm'])]:.0f} mPa·s)")
        else:
            estado.append("Válida"); causa.append("")
    out = d.copy()
    out["Estado"] = estado
    out["Causa"] = causa
    return out


# --------------------------------------------------------------------------
# 4. Segmentación
# --------------------------------------------------------------------------
def segmentos(qc: pd.DataFrame) -> dict:
    """Para cada producto elige el segmento principal (husillo y velocidad con más
    temperaturas distintas; en empate, 100 rpm) y promedia las lecturas por temperatura.

    Devuelve {producto: {"husillo", "rpm", "medias": DataFrame(T, eta_Pas, n_lect, sd_Pas), "auxiliares": DataFrame}}.
    """
    v = qc[qc["Estado"] == "Válida"]
    res = {}
    for prod, g in v.groupby("Producto", sort=False):
        opciones = []
        for (h, rpm), gg in g.groupby(["Husillo", "rpm"]):
            opciones.append((gg["T"].nunique(), 1 if rpm == 100 else 0, h, int(rpm)))
        opciones.sort(reverse=True)
        _, _, h, rpm = opciones[0]
        seg = g[(g["Husillo"] == h) & (g["rpm"] == rpm)]
        medias = (seg.groupby("T")["eta_mPas"]
                  .agg(eta_Pas=lambda s: s.mean() / 1000, n_lect="count", sd_Pas=lambda s: s.std(ddof=1) / 1000)
                  .reset_index().sort_values("T"))
        aux = g[~((g["Husillo"] == h) & (g["rpm"] == rpm))]
        res[prod] = {"husillo": h, "rpm": rpm, "medias": medias, "auxiliares": aux, "lecturas": seg}
    return res


# --------------------------------------------------------------------------
# 5. Ajuste de Arrhenius
# --------------------------------------------------------------------------
@dataclass
class Ajuste:
    producto: str
    husillo: str
    rpm: int
    T_C: np.ndarray
    eta: np.ndarray            # Pa·s (medias por temperatura)
    n: int
    B: float                   # K
    lnA: float
    A: float                   # Pa·s
    Ea: float                  # kJ/mol
    EE_Ea: float               # kJ/mol
    IC_Ea: float               # semiamplitud del IC 95 % (kJ/mol)
    R2: float
    p: float
    MAPE: float                # %
    se: float                  # error estándar residual (escala ln)
    xbar: float
    Sxx: float
    tcrit: float
    extra: dict = field(default_factory=dict)

    @property
    def Tmin(self):
        return float(np.min(self.T_C))

    @property
    def Tmax(self):
        return float(np.max(self.T_C))

    def eta_modelo(self, T_C):
        return np.exp(self.lnA + self.B / (np.asarray(T_C, float) + K0))

    def intervalo_prediccion(self, T_C):
        """IP 95 % para una nueva lectura a T_C (ec. 3), retransformado con exp."""
        x0 = 1.0 / (np.asarray(T_C, float) + K0)
        centro = self.lnA + self.B * x0
        semi = self.tcrit * self.se * np.sqrt(1 + 1 / self.n + (x0 - self.xbar) ** 2 / self.Sxx)
        return np.exp(centro - semi), np.exp(centro + semi)


def ajustar_arrhenius(T_C, eta_Pas, producto="", husillo="", rpm=100) -> Ajuste:
    """Mínimos cuadrados ordinarios de ln η frente a 1/T (ec. 2)."""
    T_C = np.asarray(T_C, float); eta = np.asarray(eta_Pas, float)
    n = len(T_C)
    if n < 3:
        raise ValueError(f"{producto}: se necesitan al menos 3 temperaturas distintas para ajustar (hay {n}).")
    x = 1.0 / (T_C + K0); y = np.log(eta)
    xbar = x.mean(); Sxx = float(((x - xbar) ** 2).sum())
    B = float(((x - xbar) * (y - y.mean())).sum() / Sxx)
    lnA = float(y.mean() - B * xbar)
    yhat = lnA + B * x
    sse = float(((y - yhat) ** 2).sum()); sst = float(((y - y.mean()) ** 2).sum())
    gl = n - 2
    se = math.sqrt(sse / gl)
    ee_B = se / math.sqrt(Sxx)
    tcrit = float(stats.t.ppf(0.975, gl))
    tstat = B / ee_B
    p = float(2 * stats.t.sf(abs(tstat), gl))
    eta_mod = np.exp(yhat)
    mape = float(np.mean(np.abs(eta - eta_mod) / eta) * 100)
    return Ajuste(producto, husillo, int(rpm), T_C, eta, n, B, lnA, math.exp(lnA),
                  B * R_GAS / 1000, ee_B * R_GAS / 1000, tcrit * ee_B * R_GAS / 1000,
                  1 - sse / sst, p, mape, se, xbar, Sxx, tcrit)


def diagnosticos(aj: Ajuste) -> dict:
    """Regresión no lineal, LOTO, IP en la temperatura central y corrección de retransformación."""
    T = aj.T_C + K0
    f = lambda TT, A, B: A * np.exp(B / TT)
    try:
        (A_nl, B_nl), _ = optimize.curve_fit(f, T, aj.eta, p0=(aj.A, aj.B), maxfev=20000)
        Ea_nl = B_nl * R_GAS / 1000
        dif_nl = abs(Ea_nl - aj.Ea) / aj.Ea * 100
    except Exception:
        Ea_nl, dif_nl = np.nan, np.nan
    loto_Ea, loto_err = [], []
    if aj.n >= 4:
        for i in range(aj.n):
            msk = np.arange(aj.n) != i
            a2 = ajustar_arrhenius(aj.T_C[msk], aj.eta[msk])
            loto_Ea.append(a2.Ea)
            pred = float(a2.eta_modelo(aj.T_C[i]))
            loto_err.append(abs(pred - aj.eta[i]) / aj.eta[i] * 100)
    Tc = 1.0 / aj.xbar - K0
    lo, hi = aj.intervalo_prediccion(Tc)
    mid = float(aj.eta_modelo(Tc))
    return {
        "Ea_no_lineal": Ea_nl, "dif_no_lineal_%": dif_nl,
        "LOTO_Ea_min": min(loto_Ea) if loto_Ea else np.nan, "LOTO_Ea_max": max(loto_Ea) if loto_Ea else np.nan,
        "LOTO_err_medio_%": float(np.mean(loto_err)) if loto_err else np.nan,
        "LOTO_err_max_%": float(np.max(loto_err)) if loto_err else np.nan,
        "T_central": Tc, "IP_inf_%": (lo / mid - 1) * 100, "IP_sup_%": (hi / mid - 1) * 100,
        "corr_retransf_%": (math.exp(aj.se ** 2 / 2) - 1) * 100,
    }


# --------------------------------------------------------------------------
# 6. Indicadores de proceso
# --------------------------------------------------------------------------
def sensibilidad(aj: Ajuste, Tref_C: float) -> float:
    """s = B/T² expresada en %/°C (ec. 4)."""
    return aj.B / (Tref_C + K0) ** 2 * 100


def margenes_5pct(aj: Ajuste, Tref_C: float):
    """Límites exactos de temperatura para η(T)/η(Tref) = 1.05 y 0.95 (ec. 4). Devuelve (−Δinf, +Δsup) en °C."""
    Tr = Tref_C + K0
    Tinf = 1.0 / (1.0 / Tr + math.log(1.05) / aj.B)
    Tsup = 1.0 / (1.0 / Tr + math.log(0.95) / aj.B)
    return Tinf - Tr, Tsup - Tr


def Tref_por_defecto(aj: Ajuste) -> float:
    """Temperatura de referencia interior al intervalo medido (múltiplo de 10 °C), de modo que
    ambos límites para η ± 5 % queden dentro de él; se prefiere 50 °C."""
    candidatos = []
    for Tr in range(10, 100, 10):
        if aj.Tmin < Tr < aj.Tmax:
            di, ds = margenes_5pct(aj, Tr)
            if aj.Tmin <= Tr + di and Tr + ds <= aj.Tmax:
                candidatos.append(Tr)
    if not candidatos:
        return round((aj.Tmin + aj.Tmax) / 2, 1)
    if 50 in candidatos:
        return 50.0
    medio = (aj.Tmin + aj.Tmax) / 2
    return float(min(candidatos, key=lambda Tr: abs(Tr - medio)))


def reduccion_potencia(aj: Ajuste, T1: float, T2: float) -> float:
    """Reducción relativa de la potencia hidráulica ideal al calentar de T1 a T2 (Q, L, D constantes)."""
    return (1 - float(aj.eta_modelo(T2)) / float(aj.eta_modelo(T1))) * 100


# --------------------------------------------------------------------------
# 7. Simulador (escenario hidráulico hipotético)
# --------------------------------------------------------------------------
def simular(aj: Ajuste, T_C: float, Q_m3h: float, D_m: float, L_m: float, mu_obj: float,
            fondos: dict, rho: float = DENSIDAD_DEF) -> dict:
    """Escenario hidráulico laminar con viscosidad newtoniana equivalente (ec. 6).

    Devuelve un diccionario con resultados y una lista de avisos. Lanza ValueError ante entradas no físicas.
    """
    if D_m is None or D_m <= 0:
        raise ValueError("El diámetro debe ser mayor que 0.")
    if L_m is None or L_m <= 0:
        raise ValueError("La longitud debe ser mayor que 0.")
    if Q_m3h is None or Q_m3h < 0:
        raise ValueError("El caudal no puede ser negativo.")
    if rho is None or rho <= 0:
        raise ValueError("La densidad debe ser mayor que 0.")
    avisos = []
    eta = float(aj.eta_modelo(T_C))
    ip_lo, ip_hi = (float(v) for v in aj.intervalo_prediccion(T_C))
    if not (aj.Tmin <= T_C <= aj.Tmax):
        avisos.append(f"La temperatura {T_C:g} °C está fuera del intervalo medido ({aj.Tmin:g}–{aj.Tmax:g} °C): "
                      "el resultado es una extrapolación.")
    torque = {h: eta / fe * 100 for h, fe in fondos.items()}
    t_mod = torque.get(aj.husillo, np.nan)
    if t_mod > 100:
        avisos.append(f"Con el husillo del modelo ({aj.husillo}) el torque estimado sería {t_mod:.1f} %: "
                      "fuera de escala.")
    elif t_mod < 10:
        avisos.append(f"Con el husillo del modelo ({aj.husillo}) el torque estimado sería {t_mod:.1f} %: "
                      "por debajo del 10 % recomendado.")
    orientativos = [h for h, t in torque.items() if 10 <= t <= 100 and h != aj.husillo]
    Q = Q_m3h / 3600.0
    area = math.pi * D_m ** 2 / 4
    v = Q / area
    Re = rho * v * D_m / eta
    dP = 128 * eta * L_m * Q / (math.pi * D_m ** 4)
    Ph = dP * Q
    if Re >= 2100:
        avisos.append(f"Re = {Re:.0f} ≥ 2100: la ecuación de Hagen-Poiseuille deja de ser válida.")
    T_obj = None
    if mu_obj is not None and mu_obj > 0:
        if mu_obj <= aj.A:
            avisos.append("La viscosidad objetivo es menor o igual que A: la temperatura no está definida.")
        else:
            T_obj = aj.B / math.log(mu_obj / aj.A) - K0
            if not (aj.Tmin <= T_obj <= aj.Tmax):
                avisos.append(f"La temperatura para {mu_obj:g} Pa·s ({T_obj:.1f} °C) está fuera del intervalo medido.")
    Tr = T_C
    s = sensibilidad(aj, Tr)
    di, ds = margenes_5pct(aj, Tr)
    return {"eta": eta, "IP": (ip_lo, ip_hi), "torque": torque, "torque_modelo": t_mod,
            "orientativos": orientativos, "s": s, "margenes": (di, ds), "v": v, "Re": Re,
            "dP_kPa": dP / 1000, "Ph_W": Ph, "T_obj": T_obj, "avisos": avisos}


# --------------------------------------------------------------------------
# 8. Verificación numérica independiente
# --------------------------------------------------------------------------
def verificar_decimal(aj: Ajuste, T_C: float, Q_m3h: float, D_m: float, L_m: float, fondos: dict) -> dict:
    """Recalcula η y ΔP con aritmética decimal de 40 dígitos y los compara con simular()."""
    getcontext().prec = 40
    pi = Decimal("3.141592653589793238462643383279502884197")
    lnA, B = Decimal(repr(aj.lnA)), Decimal(repr(aj.B))
    T = Decimal(repr(T_C)) + Decimal("273.15")
    eta = (lnA + B / T).exp()
    Q = Decimal(repr(Q_m3h)) / Decimal(3600)
    D, L = Decimal(repr(D_m)), Decimal(repr(L_m))
    dP = Decimal(128) * eta * L * Q / (pi * D ** 4)
    py = simular(aj, T_C, Q_m3h, D_m, L_m, None, fondos)
    e_eta = abs(Decimal(repr(py["eta"])) - eta) / eta
    e_dp = abs(Decimal(repr(py["dP_kPa"] * 1000)) - dP) / dP
    return {"eta_dec": float(eta), "dP_dec_kPa": float(dP / 1000), "eta_py": py["eta"], "dP_py_kPa": py["dP_kPa"],
            "dif_rel_max": float(max(e_eta, e_dp))}


# --------------------------------------------------------------------------
# 9. Flujo completo
# --------------------------------------------------------------------------
def procesar(d: pd.DataFrame) -> dict:
    """Ejecuta el flujo completo y devuelve todos los resultados."""
    tk = constante_instrumental(d)
    qc = control_calidad(d, tk)
    segs = segmentos(qc)
    ajustes, diags = {}, {}
    errores = {}
    for prod, s in segs.items():
        try:
            aj = ajustar_arrhenius(s["medias"]["T"], s["medias"]["eta_Pas"], prod, s["husillo"], s["rpm"])
            ajustes[prod] = aj
            diags[prod] = diagnosticos(aj)
        except ValueError as e:
            errores[prod] = str(e)
    return {"lecturas": d, "tabla_k": tk, "fondos": fondos_100rpm(tk), "qc": qc, "segmentos": segs,
            "ajustes": ajustes, "diagnosticos": diags, "errores": errores}


def tabla_parametros(res: dict) -> pd.DataFrame:
    filas = []
    for prod, aj in res["ajustes"].items():
        filas.append({"Producto": prod, "Husillo": aj.husillo, "rpm": aj.rpm, "n": aj.n, "gl": aj.n - 2,
                      "B (K)": aj.B, "A (Pa·s)": aj.A, "Ea (kJ/mol)": aj.Ea, "± IC 95 %": aj.IC_Ea,
                      "EE (kJ/mol)": aj.EE_Ea, "R²": aj.R2, "p": aj.p, "MAPE (%)": aj.MAPE,
                      "Intervalo (°C)": f"{aj.Tmin:g}–{aj.Tmax:g}"})
    return pd.DataFrame(filas)


def tabla_diagnostico(res: dict) -> pd.DataFrame:
    filas = []
    for prod, dg in res["diagnosticos"].items():
        aj = res["ajustes"][prod]
        filas.append({"Producto": prod, "n": aj.n,
                      "Ea no lineal (kJ/mol)": dg["Ea_no_lineal"], "Dif. no lineal (%)": dg["dif_no_lineal_%"],
                      "LOTO Ea mín": dg["LOTO_Ea_min"], "LOTO Ea máx": dg["LOTO_Ea_max"],
                      "Error LOTO medio (%)": dg["LOTO_err_medio_%"], "Error LOTO máx (%)": dg["LOTO_err_max_%"],
                      "T central (°C)": dg["T_central"], "IP 95 % inf (%)": dg["IP_inf_%"],
                      "IP 95 % sup (%)": dg["IP_sup_%"], "Corr. retransf. (%)": dg["corr_retransf_%"]})
    return pd.DataFrame(filas)


def tabla_indicadores(res: dict, escenarios: dict | None = None) -> pd.DataFrame:
    """Indicadores por producto. escenarios: {producto: [(T1, T2), ...]} para la reducción de potencia."""
    filas = []
    for prod, aj in res["ajustes"].items():
        med = res["segmentos"][prod]["medias"]
        red_obs = (1 - med["eta_Pas"].iloc[-1] / med["eta_Pas"].iloc[0]) * 100
        Tr = Tref_por_defecto(aj)
        di, ds = margenes_5pct(aj, Tr)
        esc = (escenarios or {}).get(prod) or [(max(aj.Tmin, 32.0), min(aj.Tmax, 50.0))]
        txt = "; ".join(f"{reduccion_potencia(aj, a, b):.0f} % ({a:g} → {b:g} °C)" for a, b in esc)
        filas.append({"Producto": prod, "Reducción de η medida (%)": red_obs,
                      "Intervalo": f"{med['T'].iloc[0]:g} → {med['T'].iloc[-1]:g} °C",
                      "Tref (°C)": Tr, "s (%/°C)": sensibilidad(aj, Tr),
                      "Margen inferior (°C)": di, "Margen superior (°C)": ds,
                      "Aprox. lineal ± (°C)": 5 / sensibilidad(aj, Tr),
                      "Reducción de potencia ideal": txt})
    return pd.DataFrame(filas)


ESCENARIOS_ARTICULO = {"Piña": [(32, 50)], "Naranja": [(32, 50), (32, 70)], "Mango": [(32, 50)], "Fresa": [(55, 70)]}


def ajuste_sensibilidad_todas(res: dict, producto: str):
    """Análisis de sensibilidad: ajuste del producto con todas sus temperaturas del segmento principal,
    incluidas las lecturas excluidas por superar el fondo de escala (no las «E»)."""
    s = res["segmentos"][producto]
    qc = res["qc"]
    g = qc[(qc["Producto"] == producto) & (qc["Husillo"] == s["husillo"]) & (qc["rpm"] == s["rpm"])
           & qc["T"].notna() & (qc["indicacion"] != "E") & (qc["eta_mPas"] > 0)]
    m = g.groupby("T")["eta_mPas"].mean() / 1000
    return ajustar_arrhenius(m.index.to_numpy(), m.to_numpy(), producto, s["husillo"], s["rpm"])
