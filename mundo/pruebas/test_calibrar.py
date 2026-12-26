"""Calibrar, contestar y contar."""
import json

import numpy as np
import pytest

import calibrar
from calibrar import Respuestas, ajustar, ajustar_comun, descalibrado, informe, las_que_compiten, leer_calibracion, temperatura, umbrales
from decidir import S, huella, que_tan_comun
from medidas import cinco_mejores, continente, en_colombia, intervalo, medidas, por_especie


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


def test_lo_comun_pesa_solo_si_la_gente_trae_aves_comunes():
    azar, l = np.random.default_rng(2), que_tan_comun()
    parejas = azar.integers(0, S, 200)
    corrientes = azar.choice(S, 200, p=np.exp(l) / np.exp(l).sum())
    for real, justo in ((parejas, lambda w: w == 0), (corrientes, lambda w: w >= 0.3)):
        s = azar.normal(0, 1, (200, S)).astype(np.float32)
        s[np.arange(200), real] += 3
        assert justo(ajustar_comun(s, real, np.ones(200)))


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
    assert 0.75 < c["umbral_ave"] < 0.85 and 0.15 < c["umbral_quiza"] < 0.35
    assert descalibrado(seguro, bien, np.ones(2000)) < 0.05


def test_el_corte_de_ave_no_se_cae_cuando_casi_todo_se_acierta():
    azar = np.random.default_rng(0)
    seguro = np.r_[azar.uniform(0.9, 1, 1900), azar.uniform(0.05, 0.4, 100)]
    bien = np.r_[azar.random(1900) < 0.95, azar.random(100) < 0.2]
    c = umbrales(seguro, bien, np.ones(2000))
    assert bien.mean() > 0.9 and c["umbral_ave"] == 0.5 and c["umbral_quiza"] <= c["umbral_ave"]


def test_el_corte_de_quiza_no_sube_porque_haya_pocas_dudosas():
    """Con el lugar puesto casi todo sale seguro: hay unas pocas entre 0,1 y 0,5, y aun asi el corte cae donde se acierta 1 de cada 4."""
    azar = np.random.default_rng(1)
    seguro = np.r_[azar.uniform(0.6, 1, 2500), azar.uniform(0, 0.6, 330)]
    bien = azar.random(2830) < seguro
    assert 0.15 < umbrales(seguro, bien, np.ones(2830))["umbral_quiza"] < 0.33


def test_la_calibracion_es_de_la_cabeza_que_se_va_a_usar(tmp_path, monkeypatch):
    una, otra = tmp_path / "una.npz", tmp_path / "otra.npz"
    una.write_bytes(b"pesos")
    otra.write_bytes(b"otros pesos")
    assert huella(una) != huella(otra) and huella(una, otra) == f"{huella(una)}-{huella(otra)}"
    monkeypatch.setattr(calibrar, "RUTA", tmp_path / "calibracion.json")
    calibrar.RUTA.write_text(json.dumps({"sonido": {"cabeza": huella(una), "filo": 1}}))
    assert leer_calibracion("sonido", huella(una))["filo"] == 1 == leer_calibracion("sonido")["filo"]
    with pytest.raises(SystemExit):
        leer_calibracion("sonido", huella(otra))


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


def test_cada_punto_cae_en_su_continente():
    sitios = {"Suramerica": [(4.7, -74.1), (10.5, -66.9), (-0.7, -90.3), (-54.8, -68.3), (-3.9, -32.4), (8.0, -77.1), (12.2, -69.0), (6.2, -77.4)],
              "Norteamerica": [(9.9, -84.1), (9.0, -79.5), (12.1, -86.3), (19.4, -99.1), (18.5, -66.1), (64.1, -51.7), (61.2, -149.9), (8.6, -80.1)],
              "Europa": [(40.4, -3.7), (36.0, -5.6), (64.1, -21.9), (38.7, -27.2), (35.3, 25.1), (59.9, 30.3), (56.8, 53.2), (37.5, 15.1), (41.9, 12.5)],
              "Africa": [(35.7, -5.9), (36.8, 10.2), (30.0, 31.2), (15.0, -23.5), (-1.3, 36.8), (-33.9, 18.4), (-18.9, 47.5), (-20.9, 55.5), (9.0, 38.7), (11.6, 43.1), (32.9, 13.2)],
              "Asia": [(41.0, 29.1), (31.8, 35.2), (24.7, 46.7), (15.4, 44.2), (17.0, 54.1), (28.6, 77.2), (6.9, 79.9), (-6.2, 106.8), (35.7, 139.7), (53.0, 158.6), (43.2, 76.9), (0.8, 127.4), (14.6, 121.0)],
              "Oceania": [(-33.9, 151.2), (-41.3, 174.8), (-9.4, 147.2), (-9.4, 160.0), (13.5, 144.8), (-17.8, 178.0), (21.3, -157.9), (-17.5, -149.6), (-12.5, 130.8), (-0.9, 134.1)]}
    for k, puntos in sitios.items():
        assert dict(zip(puntos, continente(*zip(*puntos)))) == dict.fromkeys(puntos, k)
    nada = float("nan")
    assert continente([nada, 4.7, nada, -75.0], [nada, nada, 100.0, 0.0]).tolist() == [""] * 4        # sin sitio, o en la Antartida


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
    # y lo mismo si contesta "no la conozco"
    timida = c | {"con_lugar": c["con_lugar"] | {"umbral_ave": 0.9999, "umbral_quiza": float(np.median(entero["con_lugar_seguro"]))}}
    poco = cuenta(Respuestas(timida).sumar(s, si, g))["con_lugar"]
    assert 0.4 < poco["top1"] < 0.55 and poco["sin_rechazar"]["top1"] > 0.9
    a, b = con["con_lugar"]["ic95"]["simple"]
    assert a <= con["con_lugar"]["top1"] <= b and con["regiones"]["Colombia"]["n"] == 160
