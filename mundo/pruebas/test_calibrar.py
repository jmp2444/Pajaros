"""Calibrar, contestar y contar."""
import numpy as np

import pytest

from calibrar import Respuestas, ajustar, descalibrado, informe, las_que_compiten, temperatura, umbrales
from decidir import S
from medidas import cinco_mejores, en_colombia, intervalo, medidas, por_especie


def respuestas_falsas(n=160, exceso=1.0, semilla=0):
    """Puntajes de n muestras entre 40 especies, con la especie correcta un poco arriba y todo multiplicado por exceso."""
    azar = np.random.default_rng(semilla)
    real = azar.integers(0, 40, n)
    s = np.full((n, S), -12.0, np.float32)
    s[:, :40] = azar.normal(0, 1, (n, 40))
    s[np.arange(n), real] += 4
    return s * 4 * exceso, real                       # con ruido de ancho 1 y ventaja de 4, lo justo es multiplicar por 4


def test_la_temperatura_deshace_un_exceso_de_confianza():
    peso = np.ones(160)
    uno, dos = (temperatura(*respuestas_falsas(exceso=e), peso) for e in (1.0, 2.0))
    assert 1.7 < dos / uno < 2.3


def test_las_que_compiten_no_pierden_la_correcta():
    azar = np.random.default_rng(3)
    s, g, real = azar.normal(0, 1, (50, 300)), azar.random((50, 300)), azar.integers(0, 300, 50)
    q, h, r = las_que_compiten(s, g, real, 20)
    i = np.arange(50)
    assert q.shape == h.shape == (50, 20) and (q[i, r] == s[i, real]).all() and (h[i, r] == g[i, real]).all()


def test_el_corte_de_ave_deja_nueve_aciertos_de_cada_diez():
    seguro = np.linspace(0, 1, 2000)
    bien = np.random.default_rng(0).random(2000) < seguro
    c = umbrales(seguro, bien, np.ones(2000))
    assert 0.75 < c["umbral_ave"] < 0.85 and 0.3 < c["umbral_quiza"] < 0.5
    assert descalibrado(seguro, bien, np.ones(2000)) < 0.05


def test_cinco_mejores_y_medidas():
    s = np.full((3, S), -5.0)
    s[0, [7, 8, 9]] = [3, 2, 1]
    s[1, [7, 8, 9]] = [1, 2, 3]
    s[2, 20] = 1
    c, real = cinco_mejores(s), np.array([7, 7, 20])
    assert c[0, :3].tolist() == [7, 8, 9] and c[1, :3].tolist() == [9, 8, 7]
    m = medidas(c, real)
    assert m["top1"] == 2 / 3 and m["top5"] == 1 and m["por_especie"] == 0.75
    assert por_especie(c, real) == {7: [2, 1, 2], 20: [1, 1, 1]}


def test_el_borde_de_colombia():
    sitios = {"Bogota": (4.71, -74.07, True), "Leticia": (-4.2, -69.95, True), "Quito": (-0.2, -78.5, False), "Caracas": (10.5, -66.9, False),
              "Riohacha": (11.5, -72.9, True), "Iquitos": (-3.75, -73.25, False), "Ciudad de Panama": (9.0, -79.5, False)}
    la, lo, si = zip(*sitios.values())
    assert en_colombia(la, lo).tolist() == list(si)


def test_el_intervalo_cuenta_personas_y_no_grabaciones():
    bien = np.r_[np.ones(500), np.zeros(500)]
    muchas, pocas = np.arange(1000), np.repeat(np.arange(10), 100)
    ancho = lambda quien, peso=None: np.ptp(intervalo(bien, quien, peso))
    assert ancho(pocas) > 5 * ancho(muchas)
    a, b = intervalo(bien, muchas, np.r_[np.ones(500), np.full(500, 0.25)])
    assert a < 0.8 < b and b - a < 0.1


def test_ajustar_y_contestar_por_partes(tmp_path):
    s, real = respuestas_falsas()
    g = np.full_like(s, 0.5)
    azar = np.random.default_rng(5)
    senal = lambda n, m: {"mejor": azar.normal(m, 1, n), "otra": azar.normal(-m, 1, n)}
    si, no = senal(160, 3), senal(100, -3)
    c = ajustar(s, g, real, np.ones(160), si, no)
    entero = Respuestas(c).sumar(s, si, g)
    partes = Respuestas(c)
    for i in range(0, 160, 70):
        partes.sumar(s[i:i + 70], {k: v[i:i + 70] for k, v in si.items()}, g[i:i + 70])
    assert (entero["con_lugar"] == partes["con_lugar"]).all()
    e = entero.estados("con_lugar")
    assert sum(e.values()) == 160 and e["no es un ave"] <= 0.03 * 160
    otros = Respuestas(c).sumar(s[:100], no)
    assert otros.estados("sin_lugar")["no es un ave"] > 90
    # el examen se puede volver a contar sin volver a contestar, pero no con otros ajustes ni con otra lista
    ids = [f"IN{i}" for i in range(160)]
    entero.guardar(tmp_path / "r.npz", ids)
    otra_vez = Respuestas.abrir(tmp_path / "r.npz", c, ids)
    assert otra_vez.estados("con_lugar") == e and (otra_vez["con_lugar"] == entero["con_lugar"]).all()
    for mal in ((c | {"filo": 3}, ids), (c, ids[1:])):
        with pytest.raises(SystemExit):
            Respuestas.abrir(tmp_path / "r.npz", *mal)
    # un ave que la app rechaza es un error, aunque la especie fuera la correcta
    cuenta = lambda r: informe(r, real, np.full(160, 1 / 160), [str(i % 50) for i in range(160)], np.full(160, 4.7), np.full(160, -74.1), {"ruido": otros})
    media = c | {"umbral_no_ave": float(np.median(entero["ave"]))}
    con, sin = cuenta(entero), cuenta(Respuestas(media).sumar(s, si, g))
    assert con["con_lugar"]["top1"] > 0.9 and 0.4 < sin["con_lugar"]["top1"] < 0.55 and sin["con_lugar"]["sin_rechazar"]["top1"] > 0.9
    a, b = con["con_lugar"]["ic95"]["simple"]
    assert a <= con["con_lugar"]["top1"] <= b and con["regiones"]["Colombia"]["n"] == 160
