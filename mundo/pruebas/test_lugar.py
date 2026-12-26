"""El modelo de lugar: que aves son probables en cada sitio y semana."""
import numpy as np
import pytest

from comun import BASE, CALCULOS, aves
from lugar import Lugar, semana

pytestmark = pytest.mark.skipif(not (BASE / "geo" / "geomodel.onnx").exists(), reason="falta el modelo geografico")
NUM = {x["nombre_cientifico"]: i for i, x in enumerate(aves())}


def test_semana():
    assert [semana(f) for f in ("2026-01-01", "2026-01-31", "2026-02-01", "2026-12-24", "2026-12-31")] == [1, 4, 5, 48, 48]


def test_cada_ave_en_su_sitio():
    p = Lugar(propio=False).probabilidad([4.71, 40.4, -35.3], [-74.07, -3.7, 149.1], ["2026-12-24"] * 3)
    copeton, petirrojo, kookaburra = NUM["Zonotrichia capensis"], NUM["Erithacus rubecula"], NUM["Dacelo novaeguineae"]
    assert p[0, copeton] > 0.5 > p[1, copeton]
    assert p[1, petirrojo] > 0.5 > p[0, petirrojo]
    assert p[2, kookaburra] > 0.5 > p[0, kookaburra]
    assert np.isnan(p).any()                      # la que no conoce queda marcada, no en cero


@pytest.mark.skipif(not (CALCULOS / "mapa_propio.npz").exists(), reason="falta nuestro mapa")
def test_nuestro_mapa_completa_al_otro():
    a = Lugar(propio=False).probabilidad([4.71], [-74.07], ["2026-12-24"])
    b = Lugar().probabilidad([4.71], [-74.07], ["2026-12-24"])
    assert not np.isnan(b).any() and ((b >= 0) & (b <= 1)).all()
    ok = ~np.isnan(a)
    assert (b[ok] >= a[ok] - 1e-6).all()
