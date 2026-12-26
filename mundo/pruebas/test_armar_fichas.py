"""Comprueba las fichas en espanol: nombres, resumenes y grabaciones. Uso: python -m pytest mundo/pruebas -q"""
import csv
import re
from collections import Counter
from pathlib import Path

import pytest

import armar_fichas
from armar_fichas import (ACA_ES, CAMPOS, DEL_MAR, MAXIMO, MENUDAS, candidatas, cojea, elegir, en_mp3, escogida, frases, imposible, limpiar, primera,
                    pulir, resumir, suena)

DATOS = Path(__file__).resolve().parent.parent / "datos"


def leer(nombre):
    with open(DATOS / nombre, encoding="utf-8") as f:
        return list(csv.DictReader(f))


AVES, FICHAS = leer("especies_mundo.csv"), leer("fichas.csv")
FICHA = {x["nombre_cientifico"]: x for x in FICHAS}
VIVAS = [f for f, a in zip(FICHAS, AVES) if a["extinta"] == "0"]


def test_una_fila_por_especie_en_el_orden_de_la_lista_maestra():
    assert list(FICHAS[0]) == CAMPOS
    assert [(f["indice"], f["nombre_cientifico"]) for f in FICHAS] == [(a["indice"], a["nombre_cientifico"]) for a in AVES]
    assert len(FICHAS) == 11131


def test_no_se_pierde_lo_que_ya_estaba():
    """Si una fuente deja de responder, el archivo saldria mas vacio sin que nadie se entere."""
    assert all(f["nombre_es"] for f in VIVAS)
    for campo, minimo in (("nombre_es", 11130), ("nombre_co", 1200), ("resumen_es", 11050), ("canto_url", 10300)):
        assert sum(bool(f[campo]) for f in FICHAS) >= minimo, campo


# ---------- nombres
@pytest.mark.parametrize("cientifico,es,co", [
    ("Turdus fuscater", "Mirlo grande", "Mirla patinaranja"),
    ("Zonotrichia capensis", "Chingolo común", "Copetón"),
    ("Rallus semiplumbeus", "Rascón de Bogotá", "Tingua bogotana"),
    ("Troglodytes musculus", "Chochín criollo sureño", "Cucarachero común"),
    ("Thraupis episcopus", "Tangara azuleja", "Azulejo"),
    ("Vultur gryphus", "Cóndor andino", "Cóndor de los Andes"),
    ("Colibri coruscans", "Colibrí rutilante", "Colibrí chillón"),
    ("Ara macao", "Guacamayo macao", "Guacamaya bandera"),
    ("Struthio camelus", "Avestruz común", ""),
    ("Passer domesticus", "Gorrión común", ""),
    ("Aptenodytes forsteri", "Pingüino emperador", ""),
    ("Falco peregrinus", "Halcón peregrino", ""),
    ("Haliaeetus leucocephalus", "Pigargo americano", ""),
    ("Nestor notabilis", "Kea", ""),
    ("Erithacus rubecula", "Petirrojo europeo", "")])
def test_aves_conocidas_con_su_nombre(cientifico, es, co):
    assert (FICHA[cientifico]["nombre_es"], FICHA[cientifico]["nombre_co"]) == (es, co)


def test_ningun_nombre_es_de_dos_especies():
    assert [n for n, k in Counter(f["nombre_es"].lower() for f in FICHAS if f["nombre_es"]).items() if k > 1] == []
    parejas = {frozenset(p) for p in ACA_ES.items()}                    # las que AviList partio y en Colombia siguen con un solo nombre
    de = {}
    for f in FICHAS:
        if f["nombre_co"]:
            otra = de.setdefault(f["nombre_co"].lower(), f["nombre_cientifico"])
            assert otra == f["nombre_cientifico"] or frozenset((otra, f["nombre_cientifico"])) in parejas, f["nombre_co"]


def test_los_nombres_vienen_bien_escritos():
    """Primera letra en mayuscula y lo demas en minuscula, salvo lo que va despues de "de", "isla"... (un lugar o un apellido)."""
    raros = []
    for n in {f[c] for f in FICHAS for c in ("nombre_es", "nombre_co")} - {""}:
        p = n.split()
        grandes = [k for k in range(1, len(p)) if p[k][0].isupper() and p[k - 1].lower() not in MENUDAS | {"isla", "islas", "von", "der", "da", "dos", "do"}
                   and p[k - 1][0].islower()]
        if not n[0].isupper() or n != " ".join(p) or re.search(r"[\d()\[\]/|;:?*_\"]|\s-|-\s", n) or n[-1] in ".,-" or grandes:
            raros.append(n)
    assert raros == []


def test_el_nombre_no_es_una_copia_del_cientifico():
    """Kea, dodo o kagu si se llaman asi en espanol: eso solo se le cree a las listas de ornitologos."""
    for f, a in zip(FICHAS, AVES):
        if armar_fichas.clave(f["nombre_es"]) in (armar_fichas.clave(a["nombre_cientifico"]), armar_fichas.clave(a["nombre_en"])) and f["nombre_es"]:
            assert f["fuente_nombre"].startswith(("SEO/BirdLife", "IOC")), f["nombre_es"]
        assert bool(f["nombre_es"]) == bool(f["fuente_nombre"]) and bool(f["nombre_co"]) == bool(f["fuente_co"])
        assert not f["nombre_co"] or f["nombre_co"] != f["nombre_es"]


# ---------- resumenes
def test_los_resumenes_son_frases_enteras_y_limpias():
    for f in FICHAS:
        r = f["resumen_es"]
        if not r:
            continue
        assert len(r) <= MAXIMO and r[0].isupper() and r[-1] in ".!", r
        assert not re.search(r"\{\{|\]\]|\[\[|<|>|''|https?:|\(|\)|&\w+;|\s{2}|\s[,.;]|[,;:]\.|\ufffd|\n", r), r
        assert not re.search(r"\b(?:de|del|en|la|el|los|las|y|a|por|con|entre)\.$", r), r
        assert "familia" not in r or not re.fullmatch(r"Es una especie de ave de la familia \w+\.", r), r


def test_cada_resumen_dice_de_donde_sale():
    casa = {"Wikipedia en español": "https://es.wikipedia.org/wiki/", armar_fichas.FUENTE_LLM: "https://en.wikipedia.org/wiki/",
            "Wikidata": "https://www.wikidata.org/wiki/Q", "": ""}
    for f in FICHAS:
        assert bool(f["resumen_es"]) == bool(f["resumen_url"]) == bool(f["fuente_resumen"])
        assert f["resumen_url"].startswith(casa[f["fuente_resumen"]]), f


def test_dos_especies_no_comparten_articulo():
    """Al partir una especie en dos, el articulo de antes solo puede ser de una."""
    urls = Counter(f["resumen_url"] for f in FICHAS if f["fuente_resumen"] == "Wikipedia en español")
    assert [u for u, k in urls.items() if k > 1] == []
    largos = Counter(f["resumen_es"] for f in FICHAS if len(f["resumen_es"]) > 145)
    assert sum(k > 1 for k in largos.values()) < 5                  # dos articulos hermanos pueden decir lo mismo


@pytest.mark.parametrize("cientifico,dice", [
    ("Vultur gryphus", "Andes"), ("Rallus semiplumbeus", "Colombia"), ("Ara macao", "rojo"), ("Ardea alba", "blanco"),
    ("Pyrocephalus rubinus", "rojo"), ("Aptenodytes forsteri", "Antártida"), ("Nestor notabilis", "Nueva Zelanda"), ("Tyto furcata", "corazón"),
    ("Struthio camelus", "África"), ("Eudocimus ruber", "rojo")])
def test_el_resumen_habla_de_esa_ave(cientifico, dice):
    assert dice in FICHA[cientifico]["resumen_es"]


@pytest.mark.parametrize("cientifico,sitio", [
    ("Rallus limicola", "Colombia"), ("Aulacorhynchus prasinus", "Bolivia"), ("Hirundo tahitica", "Asia"), ("Meiglyptes tristis", "Tailandia"),
    ("Lophura ignita", "Sumatra"), ("Brachypteryx montana", "Himalaya"), ("Amazona amazonica", "Costa Rica"), ("Anhima cornuta", "América Central")])
def test_el_resumen_no_pone_a_un_ave_donde_no_vive(cientifico, sitio):
    # articulos escritos antes de que la especie se partiera en varias: hablan de donde viven las otras
    assert sitio not in FICHA[cientifico]["resumen_es"]


# ---------- grabaciones
def test_cada_grabacion_trae_enlace_autor_y_licencia():
    for f in FICHAS:
        c = [f[x] for x in ("canto_url", "canto_pagina", "canto_autor", "canto_licencia", "canto_tipo")]
        assert all(c) or not any(c), f
        if f["canto_url"]:
            assert f["canto_url"].startswith("https://xeno-canto.org/") and f["canto_url"].lower().endswith((".mp3", ".wav")), f["canto_url"]
            numero = re.fullmatch(r"https://xeno-canto\.org/(\d+)", f["canto_pagina"])
            del_archivo = re.search(r"/XC(\d+)-", f["canto_url"])         # las de antes de 2012 no llevan el numero
            assert numero and (not del_archivo or del_archivo[1] == numero[1]), f["canto_url"]
            assert re.fullmatch(r"CC0|CC BY(?:-NC)?(?:-SA|-ND)? \d\.\d", f["canto_licencia"]), f["canto_licencia"]
            assert f["canto_tipo"] in ("canto", "canto y llamado", "llamado", "tamborileo", "sin anotar")
    assert len({f["canto_url"] for f in FICHAS} - {""}) == sum(bool(f["canto_url"]) for f in FICHAS)


def test_no_escoge_una_grabacion_dudosa_ni_un_enlace_que_no_suena():
    def g(numero, archivo, duda=False):
        return {"xc_id": numero, "costo": numero, "url": f"https://xeno-canto.org/{archivo}", "duda": duda}
    x = {"mejores": [g(1, "1."), g(2, "2.mp3", duda=True), g(3, "3.wav"), g(4, "4.mp3")]}
    rotos = {"https://xeno-canto.org/1.mp3": 404}                         # y sin el .mp3 el navegador no lo toca
    assert elegir(x, rotos) == (x["mejores"][2], "https://xeno-canto.org/3.mp3", False)


# ---------- como se arma
@pytest.mark.parametrize("frase,queda", [
    ("El águila tal, también llamada cual, es una especie de ave accipitriforme de la familia Accipitridae endémica de Java.", "Es una especie endémica de Java."),
    ("El tal es una especie de ave paseriforme de la familia Furnariidae.", ""),
    ("El tal es una especie de ave de la familia Cotingidae que habita en Colombia y Ecuador.", "Habita en Colombia y Ecuador.")])
def test_la_primera_frase_queda_sin_taxonomia(frase, queda):
    assert primera(frase) == queda


def test_no_corta_las_frases_en_las_abreviaturas():
    assert frases(limpiar("Vive entre 800 y 2100 m s. n. m. Mide unos 12 cm. de largo. Lo describió J. Gould.")) == [
        "Vive entre 800 y 2100 msnm.", "Mide unos 12 cm de largo.", "Lo describió J. Gould."]


def test_descarta_medidas_que_esa_ave_no_puede_tener():
    copeton = (20.0, 14.5)                                               # gramos y centimetros
    assert imposible("Mide unos 14 m de longitud.", copeton)
    assert imposible("Pesa entre 200 y 250 g.", copeton)
    assert not imposible("Mide entre 13 y 15 cm de longitud y pesa 20 g.", copeton)
    assert not imposible("Vive hasta los 3400 m de altitud.", copeton)


def test_descarta_lo_que_senala_algo_que_no_esta():
    assert cojea("Tiene un punto negro en medio de estas manchas.")
    assert not cojea("Tiene manchas blancas en el ala y un punto negro en medio de estas manchas.")


def test_lo_que_se_dice_de_la_hembra_no_pasa_por_ser_del_macho():
    texto = "El macho es violeta. La hembra mide 9 cm; es verde y tiene el pecho gris. Su cola es azul con puntas blancas. Vive en Panamá."
    quedan = list(candidatas(texto, False))
    assert "El macho es violeta." in quedan and "Vive en Panamá." in quedan
    assert not any(f.startswith(("Es verde", "Su cola")) for f in quedan)


def test_escoge_el_sitio_y_el_color_antes_que_la_taxonomia():
    texto = ("El tal es una especie de ave de la familia Thraupidae. Fue descrita en 1850 por Lafresnaye. Es endémica de los Andes de Colombia. "
             "Tiene la cabeza negra y el pecho amarillo. Se conocen dos subespecies.")
    assert resumir([(texto, True)])[0] == "Es endémica de los Andes de Colombia. Tiene la cabeza negra y el pecho amarillo."


def test_si_se_puede_dice_de_que_color_es():
    texto = "Vive en los Andes de Colombia. Se alimenta de insectos. Mide unos 15 cm de longitud. El macho es negro con el vientre amarillo."
    assert resumir([(texto, False)])[0].endswith("El macho es negro con el vientre amarillo.")


def test_deja_la_frase_bien_escrita_al_quitarle_la_taxonomia():
    texto = "El tal es una especie de ave paseriforme de la familia Thraupidae endémico de los Andes. Es una ave negra de America, no Americana."
    assert list(candidatas(limpiar(texto), True)) == ["Es una especie endémica de los Andes.", "Es un ave negra de América, no Americana."]


def test_lo_escogido_a_mano_usa_solo_palabras_del_articulo():
    articulo = "Se distingue por su plumaje rojo, que se le ve desde lejos hasta su cola. Vive en la selva."
    assert escogida("Ara macao", [(articulo, True)]) == "Se distingue por su plumaje rojo, que se le ve desde lejos hasta su cola."
    assert escogida("Ara macao", [("Otro texto.", True)]) == "" == escogida("Ave que no existe", [(articulo, True)])


def test_nombres_y_enlaces_parejos():
    assert pulir("Loro Gigante ") == "Loro gigante"
    assert pulir("tucán de Swainson") == "Tucán de Swainson"
    assert suena("rabirrojo") == suena("rabirojo") and suena("gorgi") == suena("gorji") and suena("chango") != suena("cango")
    assert en_mp3("https://x.org/a.wav") == "https://x.org/a.mp3" and en_mp3("https://x.org/a.MP3") == "https://x.org/a.MP3"
    assert "Laridae" in DEL_MAR
