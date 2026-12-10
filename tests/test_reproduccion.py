"""Pruebas: el núcleo reproduce las Tablas 4, 5, 6, 7, S2 y S3 del artículo (ViscoSim-Frutas 1.1.0).
Ejecutar con:  python -m pytest -q   (o  python tests/test_reproduccion.py)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from viscosim import core as c

DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data",
                     "Datos_Viscosidad_Mermeladas_UNAC2026.xlsx")
RES = c.procesar(c.leer_excel(DATOS))


def aprox(a, b, tol):
    assert abs(a - b) <= tol, f"{a} != {b} (tol {tol})"


def test_tabla4_constante_instrumental():
    k = {(r["Husillo"], r["rpm"]): r for _, r in RES["tabla_k"].iterrows()}
    aprox(k[("R3", 100)]["k (mPa·s/%)"], 12.11, 0.01); aprox(k[("R3", 50)]["k (mPa·s/%)"], 24.29, 0.01)
    aprox(k[("R5", 100)]["k (mPa·s/%)"], 48.46, 0.01); aprox(k[("R6", 100)]["k (mPa·s/%)"], 121.03, 0.01)
    aprox(k[("R5", 100)]["CV (%)"], 0.04, 0.005); aprox(k[("R6", 100)]["CV (%)"], 0.15, 0.005)


def test_elegibilidad():
    e = RES["qc"]["Estado"].value_counts()
    assert e["Válida"] == 33 and e["Excluida"] == 4 and e["Solo k"] == 3


def test_tabla5_arrhenius():
    esperado = {"Piña": (5753, 47.83, 6.11, 0.995, 2.2), "Naranja": (4442, 36.93, 14.61, 0.956, 11.2),
                "Fresa": (2778, 23.09, 15.31, 0.955, 2.6), "Mango": (2506, 20.83, 7.92, 0.959, 3.5)}
    for p, (B, Ea, ic, r2, mape) in esperado.items():
        a = RES["ajustes"][p]
        aprox(a.B, B, 0.6); aprox(a.Ea, Ea, 0.005); aprox(a.IC_Ea, ic, 0.005); aprox(a.R2, r2, 0.0006); aprox(a.MAPE, mape, 0.06)


def test_tabla6_margenes():
    esperado = {"Piña": (50, 5.51, -0.88, 0.93), "Naranja": (50, 4.25, -1.14, 1.21),
                "Mango": (40, 2.56, -1.90, 2.02), "Fresa": (60, 2.50, -1.94, 2.06)}
    for p, (Tr, s, di, ds) in esperado.items():
        a = RES["ajustes"][p]
        assert c.Tref_por_defecto(a) == Tr
        aprox(c.sensibilidad(a, Tr), s, 0.006); m = c.margenes_5pct(a, Tr); aprox(m[0], di, 0.006); aprox(m[1], ds, 0.006)


def test_tabla7_simulador():
    s = c.simular(RES["ajustes"]["Naranja"], 50, 1, 0.0508, 10, 3, RES["fondos"])
    aprox(s["eta"], 2.833, 0.0005); aprox(s["Re"], 3.2, 0.05); aprox(s["dP_kPa"], 48.1, 0.05)
    aprox(s["Ph_W"], 13.4, 0.05); aprox(s["T_obj"], 48.7, 0.05); aprox(s["torque"]["R5"], 58.5, 0.05)
    assert s["avisos"] == []


def test_tablaS3_verificacion():
    for p, T in (("Naranja", 50), ("Piña", 52), ("Fresa", 50)):
        v = c.verificar_decimal(RES["ajustes"][p], T, 1, 0.0508, 10, RES["fondos"])
        assert v["dif_rel_max"] < 1e-13
    aprox(c.simular(RES["ajustes"]["Piña"], 52, 1, 0.0508, 10, 3, RES["fondos"])["dP_kPa"], 18.6603, 0.0001)


def test_entrada_no_fisica():
    try:
        c.simular(RES["ajustes"]["Mango"], 40, 1, 0, 10, 3, RES["fondos"])
        assert False
    except ValueError:
        pass


if __name__ == "__main__":
    for nombre, f in list(globals().items()):
        if nombre.startswith("test_"):
            f(); print("OK", nombre)
