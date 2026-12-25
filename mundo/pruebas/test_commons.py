"""Las fotos de Wikimedia Commons: cuales entran a la lista y cuales no."""
import pytest

from listar_commons import fila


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
    ("ya estaba en iNaturalist", pagina(Credit="https://www.inaturalist.org/photos/55")),
])
def test_la_que_no_sirve_dice_por_que(porque, p):
    assert fila("Ara ararauna", p, tenemos={55}) == porque


def test_la_copia_de_inaturalist_que_no_tenemos_si_entra():
    assert fila("Ara ararauna", pagina(Credit="https://www.inaturalist.org/photos/56"), tenemos={55})["foto"] == 10 ** 12 + 7


def test_sin_fecha_de_toma_vale_la_de_subida():
    assert fila("Ara ararauna", pagina(DateTimeOriginal="", DateTime="2015-01-02 00:00:00"))["fecha"] == "2015-01-02"
