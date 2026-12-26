"""Las cifras de los README salen de los resultados, y las especies se cuentan bien."""
import copy
import json

import pytest

import contar_especies
import escribir_resultados as e

MODO = {"por_especie": 0.7891, "por_especie5": 0.94, "gente": 0.86, "ic95": {"por_especie": [0.775, 0.802], "gente": [0.84, 0.88]},
        "dice_ave_gente": 0.7, "acierta_si_dice_ave_gente": 0.963, "dice_ave_especie": 0.6, "acierta_si_dice_ave_especie": 0.95,
        "sin_rechazar": {"por_especie": 0.8, "gente": 0.87}, "en_la_lista": {"gente": 0.918, "aves_por_lista": 1.37},
        "estados": {"ave": 85, "quiza": 10, "no es un ave": 2, "no la conozco": 3}}
MODO |= {"desde_agosto": MODO | {"n": 3210, "especies": 1987}}
OTRO = {"por_especie": 0.72, "gente": 0.85, "le_ganamos_ic95": {"por_especie": [0.067, 0.104], "gente": [-0.04, 0.041]}}
UNO = {"muestras": 4823, "especies": 2730, "con_lugar": MODO, "sin_lugar": MODO | {"por_especie": 0.75, "gente": 0.83}, "birdnet_con_lugar": OTRO,
       "birdnet_sin_lugar": OTRO, "bioclip_con_lugar": OTRO, "bioclip_sin_lugar": OTRO, "regiones": {"Colombia": {"por_especie": 0.81, "especies": 412, "n": 610}, "Europa": {"por_especie": 1, "especies": 3, "n": 9}},
       "no_ave": {"aves_rechazadas": 0.021, "prueba_ruido": {"no es un ave": 1078, "ave": 6, "quiza": 4, "no la conozco": 16}},
       "por_especie": {"0": [3, 1, 2], "1": [2, 1, 1], "2": [1, 0, 1]}, "por_especie_sin_lugar": {"0": [3, 0, 2], "1": [2, 1, 1], "2": [1, 0, 0]}}


def resultados():
    r = {"sonido": {"parejo": copy.deepcopy(UNO), "comunes": copy.deepcopy(UNO)}, "foto": copy.deepcopy(UNO), "foto_grande": copy.deepcopy(UNO)}
    for k in ("foto", "foto_grande"):
        r[k]["raras"] = copy.deepcopy(UNO) | {"regiones": {"Colombia": {"por_especie": 0.61, "especies": 206, "n": 300}}}
    r["foto"]["no_ave"] = {"aves_rechazadas": 0.03, "Actinopterygii": {"no es un ave": 90, "quiza": 10}}
    return r


def test_cada_especie_se_cuenta_una_vez(tmp_path, monkeypatch):
    monkeypatch.setattr(contar_especies, "RESULTADOS", tmp_path)
    for k, r in resultados().items():
        (tmp_path / f"{k}.json").write_text(json.dumps(r), encoding="utf-8")
    r = contar_especies.examenes()
    assert r["canto"] == {0: [6, 2, 0], 1: [4, 2, 2], 2: [2, 0, 0]} == r["foto_grande"]          # los dos examenes sumados
    filas = [{"conoce_canto": 1, "conoce_foto": 0, "canto_pruebas": a, "canto_aciertos": b, "canto_aciertos_sin_lugar": b // 2, "foto_pruebas": c, "foto_aciertos": d,
              "foto_aciertos_sin_lugar": 0} for a, b, c, d in ((6, 2, 0, 0), (4, 2, 1, 1), (2, 0, 3, 1), (0, 0, 0, 0), (3, 0, 1, 1))]
    con, sin = ("la conoce", "probada", "una vez", "la mitad"), ("una vez, sin lugar", "la mitad, sin lugar", "una o dos pruebas")
    x = contar_especies.contar(filas, ("canto",))
    assert [x[k] for k in con] == [5, 4, 2, 1] and [x[k] for k in sin] == [2, 0, 1]
    # la ultima acerto su unica foto, pero de sus cuatro pruebas acerto una: no es la mitad
    x = contar_especies.contar(filas, ("canto", "foto"))
    assert [x[k] for k in con] == [5, 4, 4, 1] and [x[k] for k in sin] == [2, 0, 0]


def test_las_cifras_llegan_a_los_documentos():
    cuenta = {"probada": 9000, "una vez": 7400, "la mitad": 6500, "la conoce": 10900, "una vez, sin lugar": 6900, "la mitad, sin lugar": 6100, "una o dos pruebas": 3050}
    especies = {"mundo": {"vivas": 10976} | {k: cuenta for k in e.GRUPOS}, "Colombia": {"vivas": 1900} | {k: cuenta for k in e.GRUPOS}}
    for escribe in (e.completo, e.corto):
        t = e.poner(f"antes\n{e.ABRE}\nviejo\n{e.CIERRA}\ndespues", escribe(resultados(), especies))
        assert t.startswith("antes\n") and t.endswith("\ndespues") and "viejo" not in t
        assert "**Reconoció 7.400 especies de aves**, el 67 % de las 10.976 que viven hoy" in t and "Otras 1.976 no quedaron en ningún examen" in t
        assert "Sin decirle el lugar son 6.900 y 6.100." in t and "De 3.050 solo había una o dos pruebas." in t
        assert "| Foto en la página, solo tomadas desde agosto | 3.210 | 1.987 |" in t and "raras, solo tomadas" not in t
        assert "| **78,9 %** (77,5 a 80,2) | 94,0 % | 86,0 % (84,0 a 88,0) | 75,0 % | 83,0 % |" in t
        assert e.poner(t, escribe(resultados(), especies)) == t                          # repetir no cambia nada
        for linea in t.split("\n"):
            assert not linea.startswith("|") or linea.count("|") > 3
    entero = "\n".join(e.completo(resultados(), especies))
    assert "entre −4,0 y +4,1" in entero and "BirdNET+ solo" in entero and "BioCLIP 2.5 solo" in entero and "| Fotos de peces | 100 | 10,0 % | 0,0 % |" in entero
    # por region, las fotos de los dos examenes juntas: 412 especies a 81 % y 206 a 61 %. Con menos de 30 pruebas no hay cifra
    assert "| Colombia | 81,0 % de 412 especies, 610 grabaciones | 74,3 % de 618 especies, 910 fotos |" in entero and "| Europa | sin datos | sin datos |" in entero
    assert '| Aves de las que dice "no la conozco" | 3,0 % |' in entero
    assert "hackathon" not in entero
    uno = {"top1": 0.65, "top3": 0.835, "por_especie": 0.6, "ic95": [0.585, 0.697]}
    con_bogota = resultados() | {"bogota": {"grabaciones": 390, "de_una_persona": 184, "quitadas": 4, "personas": 76, "especies": 20} | {
        k: uno for k in ("hackathon", "entre_23", "entre_todas", "entre_todas_en_bogota")}}
    for escribe in (e.completo, e.corto):
        assert "| El de la hackathon, entre 23 aves | **65,0 %** (58,5 a 69,7) | 83,5 % | 60,0 % |" in "\n".join(escribe(con_bogota, especies))
    solo_pagina = {k: v for k, v in resultados().items() if k != "foto_grande"}
    for grupo in especies.values():
        del grupo["foto, computador"], grupo["canto o foto, computador"]
    assert "computador" not in "\n".join(e.corto(solo_pagina, especies))
    with pytest.raises(AssertionError):
        e.poner("sin marcas", ["x"])


def test_los_numeros_sueltos_se_cambian_en_su_sitio():
    t = "con <!--=cantos-->CUANTOS<!--=--> cantos y <!--=fotos_mediano-->9<!--=--> fotos"
    v = {"cantos": "19.728", "fotos_mediano": "270.000"}
    listo = e.sueltos(t, v)
    assert listo == "con <!--=cantos-->19.728<!--=--> cantos y <!--=fotos_mediano-->270.000<!--=--> fotos" == e.sueltos(listo, v)
    with pytest.raises(KeyError):
        e.sueltos("<!--=otro-->1<!--=-->", v)
