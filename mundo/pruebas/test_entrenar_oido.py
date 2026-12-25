"""Piezas del entrenamiento de la cabeza de sonido que no necesitan los datos grandes."""
from types import SimpleNamespace

import numpy as np
import pytest

torch = pytest.importorskip("torch")
import entrenar_oido as eo  # noqa: E402
from decidir import REDES, juntar, oir_ventanas  # noqa: E402
from entrenar_oido import S, a_byte, de_byte, fecha_util  # noqa: E402
from limpieza import para_validar  # noqa: E402
from tarjeta import Adam, PasoPorEspecie  # noqa: E402


def test_el_lugar_en_un_byte_no_pierde_nada_que_importe():
    g = np.array([[np.nan, 0.0, 1e-7, 1e-6, 1e-4, 0.01, 0.3, 1.0]])
    lg, nada = de_byte(torch.from_numpy(a_byte(g)))
    assert nada.tolist() == [[1.0] + [0.0] * 7]
    assert np.allclose(lg[0, 1:].numpy(), np.log(np.maximum(g[0, 1:], 1e-6)), atol=0.03)


def test_fechas_incompletas_no_tumban_el_lugar():
    assert fecha_util("2026-05-03") == "2026-05-03"
    for f in ("2026-00-00", "2026-05-00", "2026", ""):
        assert fecha_util(f) == "2026-06-15"


def test_validan_personas_completas_y_siempre_las_mismas():
    assert para_validar("Ana Ruiz") == para_validar("ana  ruiz")
    parte = np.mean([para_validar(f"persona {i}") for i in range(4000)])
    assert 0.22 < parte < 0.28


@pytest.mark.parametrize("propia", [True, False])
def test_se_entrena_y_se_contesta_con_la_misma_cuenta(propia):
    """Lo que guarda el entrenamiento, usado como lo usa la app, da el mismo puntaje que la red que se entreno."""
    azar, largo = np.random.default_rng(1), dict(zip(REDES, (6, 9)))
    v = {m: azar.normal(1, 2, (4, largo[m])).astype(np.float32) for m in REDES}
    bases = {m: (azar.normal(0, 1, (S, largo[m])).astype(np.float32), azar.normal(0, 1, S).astype(np.float32)) for m in REDES}
    red = eo.Oido({m: torch.from_numpy(x) for m, x in v.items()}, bases, adapta=5, propia=propia, filo=0.6, volumen=0.4, sesgo=True).eval()
    with torch.no_grad():
        for p in (*([red.w] if propia else []), red.b, red.sube.weight):
            p.normal_(0, 0.3)
    # dos grabaciones: una de tres ventanas, que no suenan igual de fuerte, y otra de una
    orden, fuerte = [0, 1, 2, 3, 3, 3], np.array([0.02, 1.0, 0.3])
    t = {"fuerte": torch.tensor([[0.02, 1, 0.3], [1, 0, 0]]), "x": torch.cat([torch.from_numpy(v[m][orden]) for m in REDES], 1)}
    for fuerza in (1.0, 0.5):
        with torch.no_grad():
            espero = red(t, fuerza).numpy()
        piezas, numeros = red.para_usar(fuerza)
        s = oir_ventanas(v, piezas)
        assert np.allclose(juntar(s[:3], numeros["filo"], fuerte, numeros["volumen"]), espero[0], atol=1e-3)
        assert not np.allclose(juntar(s[:3], numeros["filo"]), espero[0], atol=0.05)          # el volumen si cuenta
        assert np.allclose(juntar(s[3:], numeros["filo"], np.array([0.0]), numeros["volumen"]), espero[1], atol=1e-3)


def test_el_paso_por_especie_no_toca_las_que_no_tienen_ejemplos():
    w = torch.nn.Parameter(torch.zeros(3, 4))
    paso = PasoPorEspecie([w], torch.tensor([[1.0], [0.0], [1.0]]))
    for _ in range(5):
        (w * torch.tensor([[1.0], [1.0], [0.0]])).sum().backward()
        paso.dar(0.01, 0.0)
    assert (w[0] < -0.03).all() and (w[1:] == 0).all()


def test_nuestro_adam_da_los_mismos_pasos_que_el_de_pytorch():
    torch.manual_seed(0)
    a = torch.nn.Parameter(torch.randn(4, 3))
    b, x = torch.nn.Parameter(a.detach().clone()), torch.randn(10, 4)
    uno, dos = Adam([{"params": [a], "paso": 0.01, "freno": 0.1}]), torch.optim.AdamW([b], lr=0.01, weight_decay=0.1)
    for _ in range(20):
        (x @ a).tanh().square().sum().backward()
        uno.dar()
        dos.zero_grad()
        (x @ b).tanh().square().sum().backward()
        dos.step()
    assert torch.allclose(a, b, atol=1e-5)


def test_fundir_da_el_promedio_de_los_entrenamientos():
    azar, largo = np.random.default_rng(2), dict(zip(REDES, (6, 9)))
    vec = {m: torch.from_numpy(azar.normal(1, 2, (4, largo[m])).astype(np.float32)) for m in REDES}
    bases = {m: (azar.normal(0, 1, (S, largo[m])).astype(np.float32), np.zeros(S, np.float32)) for m in REDES}
    o = SimpleNamespace(adapta=5, paso_propia=0.0, paso_sesgo=0.0, filo=1.0, volumen=0.0)
    redes = [eo.Oido(vec, bases, 5).eval() for _ in range(3)]
    with torch.no_grad():
        for r in redes:
            r.sube.weight.normal_(0, 0.3)
        junta = eo.fundir([{"estado": r.state_dict()} for r in redes], SimpleNamespace(vec=vec), bases, o).eval()
        t = {"fuerte": torch.ones(4, 1), "x": torch.cat([vec[m] for m in REDES], 1)}
        espero = sum(r(t) for r in redes) / 3
        assert torch.allclose(junta(t), espero, atol=1e-3)
        assert not torch.allclose(redes[0](t), espero, atol=0.1)
