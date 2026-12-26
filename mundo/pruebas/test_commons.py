"""Las fotos de Wikimedia Commons: cuales entran a la lista y cuales no."""
import pytest

from listar_commons import fila, mismo_nombre


def pagina(titulo="File:Loro en su rama.jpg", mime="image/jpeg", ancho=4000, alto=3000, mini="https://upload.wikimedia.org/a/thumb/b/500px-b.jpg", **m):
    m = {"LicenseShortName": "CC BY-SA 4.0", "DateTimeOriginal": "2019-05-04 10:11:12", "Artist": "<a href='x'>Ana</a>", "Categories": "Aves"} | m
    return {"pageid": 7, "title": titulo, "imageinfo": [{"mime": mime, "width": ancho, "height": alto, "thumburl": mini, "extmetadata": {k: {"value": v} for k, v in m.items()}}]}


def test_la_que_sirve_queda_con_autor_licencia_y_un_numero_que_no_choca():
    x = fila("Ara ararauna", pagina(GPSLatitude="4.6", GPSLongitude="raro"))
    assert (x["especie"], x["foto"], x["autor"], x["licencia"], x["fecha"]) == ("Ara ararauna", 10 ** 12 + 7, "Ana", "CC BY-SA 4.0", "2019-05-04")
    assert (x["lat"], x["lon"], x["parte"]) == ("4.6", "", "entrena")


@pytest.mark.parametrize("porque, p", [
    ("no es JPG o es muy pequena", pagina(mime="image/png")),
    ("no es JPG o es muy pequena", pagina(ancho=280)),
    ("no es JPG o es muy pequena", pagina(mini="https://upload.wikimedia.org/a/b.jpg")),
    ("lamina, mapa o museo", pagina("File:Ara ararauna range map.jpg")),
    ("lamina, mapa o museo", pagina(Categories="Bird specimens|Aves")),
    ("licencia", pagina(LicenseShortName="CC BY-NC 4.0")),
    ("licencia", pagina(LicenseShortName="CC BY-ND 4.0")),
    ("licencia", pagina(LicenseShortName="GFDL")),
    ("fecha", pagina(DateTimeOriginal="1911-02-03")),
    ("fecha", pagina(DateTimeOriginal="2026-03-01 08:00:00")),            # desde ese dia son del examen
    ("fecha", pagina(DateTimeOriginal="2026")),                           # sin mes no se sabe si es de antes
    ("fecha", pagina(Credit="https://www.inaturalist.org/photos/58")),         # en Commons dice 2019, pero se tomo en abril de 2026
    ("ya estaba en iNaturalist", pagina(Credit="https://www.inaturalist.org/photos/55")),
    ("ya estaba en iNaturalist", pagina("File:Ara ararauna 1234567.jpg", Categories="Media from iNaturalist")),
    ("sin autor", pagina(Artist="")),                                     # CC BY y CC BY-SA piden nombrarlo
])
def test_la_que_no_sirve_dice_por_que(porque, p):
    assert fila("Ara ararauna", p, tenemos={55, 1234567}, copias={58: ("9", "1.000", "2.000", "2026-04-01")}) == porque


def test_la_copia_de_inaturalist_que_no_tenemos_si_entra():
    assert fila("Ara ararauna", pagina(Credit="https://www.inaturalist.org/photos/56"), tenemos={55})["foto"] == 10 ** 12 + 7


def test_sin_fecha_de_toma_vale_la_de_subida():
    assert fila("Ara ararauna", pagina(DateTimeOriginal="", DateTime="2015-01-02 00:00:00"))["fecha"] == "2015-01-02"


def test_se_sabe_de_quien_es_aunque_en_commons_salga_con_otro_nombre():
    copias, cuentas = {56: ("6924064", "1.234", "110.500", "2018-03-02")}, {"jamesbirdtourasia": "6924064", "jameseatonfromkualalumpur": "6924064"}
    de = lambda **m: fila("Ara ararauna", pagina(**m), copias=copias, cuentas=cuentas)
    x = de(Artist="no rights reserved", Credit="https://www.inaturalist.org/photos/56")                  # por la foto que Commons copio
    assert (x["persona"], x["lat"], x["lon"], x["fecha"], x["autor"]) == ("6924064", "1.234", "110.500", "2018-03-02", "no rights reserved")
    assert de(Artist='<a href="https://www.inaturalist.org/users/77">J.</a>')["persona"] == "77"           # por el enlace a su cuenta
    assert de(Artist='<a href="https://www.inaturalist.org/people/james_birdtourasia">J.</a>')["persona"] == "6924064"
    assert de(Artist="James Eaton from Kuala Lumpur")["persona"] == "6924064"                              # por el nombre
    assert de(Artist="Ana")["persona"] == "commons Ana"


def test_un_autor_escrito_largo_queda_completo():
    largo = "derivative work: Snowmanradio ( talk ) Chalcopsitta_sintillata_-drinking_nectar_from_small_cup.jpg : Maureen"
    assert fila("Ara ararauna", pagina(Artist=largo))["autor"] == largo
    assert fila("Ara ararauna", pagina(Artist="", LicenseShortName="Public domain"))["autor"] == "sin nombre"


@pytest.mark.parametrize("a, b, es", [
    ("Forest Jarvis", "Forest Botial-Jarvis", True),
    ("Adri Constantino", "Adrian Constantino", True),
    ("Wich’yanan Limparungpatthanakij", "Wich’yanan (Jay) Limparungpatthanakij", True),
    ("James Eaton from Kuala Lumpur", "James Eaton", True),
    ("Christoph Moning", "Christoph Steffen", False),
    ("Alexandre", "Alexandre Vidal", False),                              # un solo nombre no alcanza
    ("", "James Eaton", False),
])
def test_dos_nombres_de_la_misma_persona(a, b, es):
    assert mismo_nombre(a, b) == mismo_nombre(b, a) == es
