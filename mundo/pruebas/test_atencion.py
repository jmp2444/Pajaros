"""Los bloques de atencion de BirdNET+ comprimidos, y como entran en nuestra cabeza."""
import numpy as np
import pytest

import atencion
from liviano import con_4_bits, en_cuatro_bits
from decidir import REDES, S, conoce, oir_ventanas


def cabeza_al_azar(azar, p=0.6, ancho=(6, 9), adapta=5):
    """Una cabeza chica como la que guarda entrenar_oido.py, y la recta original de BirdNET que lleva por dentro."""
    sabe = conoce("birdnet")
    wb, bb = azar.normal(0, 1, (S, ancho[0])).astype(np.float32), azar.normal(0, 1, S).astype(np.float32)
    wb[~sabe], bb[~sabe] = 0, -12
    n = sum(ancho)
    c = {"w": np.concatenate([p * wb, azar.normal(0, 1, (S, ancho[1]))], 1).astype(np.float32), "b": azar.normal(0, 1, S).astype(np.float32) + p * bb,
         "baja": azar.normal(0, 1, (adapta, n)).astype(np.float32), "baja_b": azar.normal(0, 1, adapta).astype(np.float32),
         "sube": azar.normal(0, 0.3, (n, adapta)).astype(np.float32)}
    return c, {"peso": dict(zip(REDES, (p, 0.4)))}, wb, bb


def test_las_columnas_son_las_aves_que_conoce_birdnet():
    assert (atencion.especies() == np.flatnonzero(conoce("birdnet"))).all()


@pytest.mark.parametrize("cuanto", [0.0, 0.5, 1.0, 1.25])
def test_doblar_la_recta_en_la_cabeza_no_cambia_la_cuenta(cuanto):
    azar = np.random.default_rng(4)
    c, numeros, wb, bb = cabeza_al_azar(azar)
    v = {m: azar.normal(1, 2, (3, k)).astype(np.float32) for m, k in zip(REDES, (6, 9))}
    v["atencion"] = azar.normal(0, 1, (3, len(atencion.especies()))).astype(np.float32)
    antes, copia = oir_ventanas(v, c), {k: x.copy() for k, x in c.items()}
    falta = v["atencion"] - (1 - atencion.RECTA) * (v["birdnet"] @ wb.T + bb)[:, atencion.especies()]
    espero = antes.copy()
    espero[:, atencion.especies()] += cuanto * 0.6 * falta
    nueva, num = atencion.doblar(c, numeros, wb, bb, cuanto)
    assert np.allclose(oir_ventanas(v, nueva | {"atencion": num["atencion"]}), espero, atol=2e-4)
    c["w"] += azar.normal(0, 0.1, c["w"].shape).astype(np.float32)             # ya entrenada, la recta de BirdNET no queda igual
    nueva, num = atencion.doblar(c, numeros, wb, bb, cuanto)
    juntos = atencion.con_cada_dosis(np.concatenate([v[m] for m in REDES], 1), v["atencion"], c, numeros, wb, bb, (0.3, cuanto))[cuanto]
    assert np.allclose(oir_ventanas(v, nueva | {"atencion": num["atencion"]}), juntos, atol=2e-4)
    copia = {k: x.copy() for k, x in c.items()}
    atencion.doblar(c, numeros, wb, bb, cuanto)
    no = ~conoce("birdnet")
    assert no.any() and np.allclose(espero[:, no], antes[:, no])              # las que BirdNET no conoce quedan igual
    assert all((c[k] == copia[k]).all() for k in c)                           # y la cabeza de partida no se toca


def test_en_cuatro_bits_se_parece_a_la_matriz():
    azar = np.random.default_rng(6)
    w = np.concatenate([azar.normal(0, 1, (5, 1024)) * np.array([[0.01], [1], [30], [0.2], [5]]), np.zeros((1, 1024))]).astype(np.float32)
    q, escala = en_cuatro_bits(w)
    assert q.dtype == np.int8 and np.abs(q).max() <= 7 and not q[5].any()
    aparta = ((q * escala[:, None] - w) ** 2).sum(1)[:5] / (w[:5] ** 2).sum(1)
    assert (aparta < 0.02).all()                                               # la escala de cada fila es la suya
    x = azar.normal(0, 1, 1024).astype(np.float32)
    assert np.allclose((q * escala[:, None]) @ x, w @ x, atol=0.6 * np.linalg.norm(w, axis=1).max())


def test_los_bloques_partidos_dan_la_cuenta_de_la_atencion(monkeypatch):
    onnx, ort = pytest.importorskip("onnx"), pytest.importorskip("onnxruntime")
    from onnx import TensorProto, helper
    azar, aves = np.random.default_rng(5), 11
    c = {f"{h}.{p}": (azar.integers(-7, 8, (aves, 1024)).astype(np.int8), azar.uniform(0.1, 0.3, aves).astype(np.float32), azar.normal(0, 1, aves).astype(np.float32))
         for h in atencion.BLOQUES for p in ("att", "cla")}
    c["h1.att"][2][0] = 50                                                     # se pasa del tope de 10
    monkeypatch.setattr(atencion, "piezas", lambda: c)
    h = {"h1": azar.normal(0, .1, (2, 1024, 7)).astype(np.float32), "h2": azar.normal(0, .1, (2, 1024, 15)).astype(np.float32)}
    espero = 0
    for k, (_, peso) in atencion.BLOQUES.items():
        a, d = (np.einsum("sh,nht->nst", q * e[:, None], h[k]) + b[:, None] for q, e, b in (c[f"{k}.{p}"] for p in ("att", "cla")))
        a = np.exp(np.clip(a, -10, 10))
        espero = espero + peso * (a / a.sum(-1, keepdims=True) * d).sum(-1)
    donde = np.array([4, 0, -1, 10, 7, 7])                                     # en otro orden, y con un ave que BirdNET no conoce
    for trozos in (1, 3):
        nodos, pesos = atencion.bloques(donde, trozos)
        nodos.append(helper.make_node("Concat", [f"atencion.{i}" for i in range(trozos)], ["sale"], axis=1))
        g = helper.make_graph(nodos, "x", [helper.make_tensor_value_info(k, TensorProto.FLOAT, ["n", 1024, v.shape[2]]) for k, v in h.items()],
                              [helper.make_tensor_value_info("sale", TensorProto.FLOAT, ["n", len(donde)])], pesos)
        m = con_4_bits(helper.make_model(g, opset_imports=[helper.make_opsetid("", 18)], ir_version=9))
        onnx.checker.check_model(m)
        dice = ort.InferenceSession(m.SerializeToString(), providers=["CPUExecutionProvider"]).run(None, h)[0]
        assert np.allclose(dice[:, donde >= 0], espero[:, donde[donde >= 0]], atol=1e-3) and not dice[:, 2].any()
