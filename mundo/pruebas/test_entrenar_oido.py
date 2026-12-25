"""Piezas del entrenamiento de la cabeza de sonido que no necesitan los datos grandes."""
import numpy as np
import pytest

torch = pytest.importorskip("torch")
import entrenar_oido as eo  # noqa: E402
from decidir import corregir, juntar  # noqa: E402
from entrenar_oido import S, a_byte, de_byte, fecha_util  # noqa: E402
from limpieza import para_validar  # noqa: E402
from tarjeta import Adam, PasoPorEspecie  # noqa: E402


def test_el_lugar_en_un_byte_no_pierde_nada_que_importe():
    g = np.array([[np.nan, 0.0, 1e-7, 1e-6, 1e-4, 0.01, 0.3, 1.0]])
    lg, nada = de_byte(torch.from_numpy(a_byte(g)))
    assert nada.tolist() == [[True] + [False] * 7]
    assert np.allclose(lg[0, 1:].numpy(), np.log(np.maximum(g[0, 1:], 1e-6)), atol=0.03)


def test_fechas_incompletas_no_tumban_el_lugar():
    assert fecha_util("2026-05-03") == "2026-05-03"
    for f in ("2026-00-00", "2026-05-00", "2026", ""):
        assert fecha_util(f) == "2026-06-15"


def test_validan_personas_completas_y_siempre_las_mismas():
    assert para_validar("Ana Ruiz") == para_validar("ana  ruiz")
    parte = np.mean([para_validar(f"persona {i}") for i in range(4000)])
    assert 0.22 < parte < 0.28


@pytest.mark.parametrize("nombre, modelos", [("doble", ("birdnet", "perch")), ("navegador", ("birdnet",))])
def test_se_entrena_y_se_contesta_con_la_misma_cuenta(nombre, modelos):
    """Lo que guarda el entrenamiento, usado como lo usa la app, da el mismo puntaje que la red que se entreno."""
    azar, largo = np.random.default_rng(1), {"birdnet": 6, "perch": 9}
    v = {m: azar.normal(1, 2, (4, largo[m])).astype(np.float32) for m in modelos}
    d = type("D", (), {"modelos": modelos, "vec": {m: torch.from_numpy(x) for m, x in v.items()}})
    bases = {m: (azar.normal(0, 1, (S, largo[m])).astype(np.float32), azar.normal(0, 1, S).astype(np.float32)) for m in modelos}
    red = eo.Oido(nombre, d, bases, adapta=5).eval()
    with torch.no_grad():
        for p in (red.w, red.b, red.sube.weight):
            p.normal_(0, 0.3)
    # dos grabaciones: una de tres ventanas y otra de una
    hay = torch.tensor([[1.0, 1, 1], [1, 0, 0]])
    orden = [0, 1, 2, 3, 3, 3]
    t = {"hay": hay, **{m: torch.from_numpy(x[orden]) for m, x in v.items()}}
    for fuerza in (1.0, 0.5):
        with torch.no_grad():
            espero = red(t, fuerza).numpy()
        piezas, numeros = red.para_usar(fuerza)
        s = corregir(piezas | numeros, v)
        assert np.allclose(juntar(s[:3]), espero[0], atol=1e-3)
        assert np.allclose(juntar(s[3:]), espero[1], atol=1e-3)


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
