"""La misma cuenta de la pagina, hecha aparte en Python, para comparar. Sale de mundo/decidir.py, la del proyecto.

  python web/pruebas_mundo/referencia.py cuenta      casos inventados (salidas/cuenta.json y cajas.json), sin modelos
  python web/pruebas_mundo/referencia.py pesos       los modelos de salidas/ a los que onnx.js les saco los pesos
  python web/pruebas_mundo/referencia.py lugares     los sitios de salidas/lugares.json, con Lugar(), el del servidor
  python web/pruebas_mundo/referencia.py paridad     los audios de salidas/paridad.json, con el oido de la pagina y Lugar()
  python web/pruebas_mundo/referencia.py fotos       las fotos de salidas/fotos.json, con el ojo que ahi diga
  python web/pruebas_mundo/referencia.py ajuste      60 cantos y 60 fotos de gente que no entreno, con el motor del servidor

No usa nada del codigo de la pagina. Lo llaman p_cuenta.cjs, p_lugar.cjs, p_paridad.cjs, p_foto.cjs, p_fotoreal.cjs y p_ajuste.cjs.
"""
import json
import sys
from pathlib import Path

import av
import numpy as np
import onnx
import onnxruntime

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
MUNDO, SALIDAS = RAIZ / "web" / "publico" / "mundo", AQUI / "salidas"
sys.path.insert(0, str(RAIZ / "mundo"))
import decidir as D  # noqa: E402
import ojo as O  # noqa: E402
from comun import SR, abrir_audio, energia, partir, ventanas  # noqa: E402
from lugar import Lugar  # noqa: E402
from ojo import a_entrada, caja_del_ave, encuadrar  # noqa: E402
from ojo import abrir as abrir_foto  # noqa: E402


class Toma:
    """x @ Toma(k) es x[:, k]"""
    __array_ufunc__ = None
    T = property(lambda self: self)

    def __init__(self, k, por=1):
        self.k, self.por = k, por

    def __rmatmul__(self, x):
        return x[:, self.k] * self.por


def sin_cabeza(especies):
    """El ojo de la pagina ya da los puntajes y, al final, que tanto parece un ave. Con esto puntaje_foto() y senales_foto() juntan
    las dos vistas como siempre, sin pasarlas por la cabeza de ojo.npz."""
    todo, n = slice(None), len(especies)
    c = {"baja": Toma(todo), "baja_b": 0, "sube": Toma(todo, 0), "w": Toma(slice(n)), "b": 0, "especies": especies, "w_ave": Toma(n), "b_ave": 0}
    D.cabeza_foto, O.normalizar = lambda red=None: c, lambda v, red=None: v


def contestar(l, especies, otras, g, c, cuantas=60, peso=None, fuerza=None, comun=None):
    """l: (tramos, salidas del modelo). g: probabilidad de cada especie en el lugar, o None. fuerza: la energia de cada tramo.
    comun: que tan comun es cada salida. Con peso es una foto: l trae la vista del centro y, si hubo recorte, la del recorte."""
    n, l = len(especies), np.asarray(l, float)
    if peso is None:
        s = D.juntar(l[:, :n], c.get("filo", 1.0), None if fuerza is None else np.asarray(fuerza, float), c.get("volumen", 0.0))
        senales = D.senales(s, l[:, n:].max(1).mean())
    else:
        sin_cabeza(especies)
        D.RECORTE = peso
        s = D.puntaje_foto(l[:1], l[-1:])[:, especies]
        senales, s = {k: v[0] for k, v in D.senales_foto(l[:1], l[-1:], s).items()}, s[0]
    m = c["sin_lugar" if g is None else "con_lugar"]
    p = D.seguridad(D.con_lugar(s, None if g is None else g[especies], c, comun), m["temperatura"])
    ave = D.es_ave(senales, c)
    estado, _ = D.decidir(p, {**m, "umbral_no_ave": c["umbral_no_ave"]}, ave)
    k = np.argsort(-p, kind="stable")[:cuantas]          # mas de 5: con la GPU la quinta y la sexta pueden cambiar de puesto
    sale = {"estado": estado, "ave": float(ave), "lista": [{"i": int(especies[j]), "p": float(p[j])} for j in k]}
    if otras and estado == "no_es_ave":
        sale["otra"] = otras[int(l[:, n:].max(0).argmax())]
    return sale


def cuenta():
    casos = json.loads((SALIDAS / "cuenta.json").read_text(encoding="utf-8"))
    sale = [contestar(x["tramos"], np.array(x["especies"]), x["otras"],
                      None if x["lugar"] is None else np.array(x["lugar"], float), x["c"], peso=x.get("peso"), fuerza=x.get("energia"),
                      comun=x.get("comun") and np.array(x["comun"])) for x in casos]
    (SALIDAS / "cuenta_ref.json").write_text(json.dumps(sale), encoding="utf-8")
    cajas = json.loads((SALIDAS / "cajas.json").read_text(encoding="utf-8"))
    sale = [caja_del_ave(np.array(x["mapa"], np.float32).reshape(18, 18), x["ancho"], x["alto"]) for x in cajas]
    (SALIDAS / "cajas_ref.json").write_text(json.dumps(sale), encoding="utf-8")
    # donde empieza cada tramo, con grabaciones de cualquier largo
    sale = [{"largo": n, "inicios": (ventanas(np.zeros(n, np.float32), None)[1] * SR).round().astype(int).tolist()}
            for n in np.random.default_rng(5).integers(16000, 75 * SR, 100).tolist()]
    (SALIDAS / "cortes_ref.json").write_text(json.dumps(sale), encoding="utf-8")
    # que tan fuerte suena cada tramo. En 64 bits: con los 32 del proyecto la transformada de numpy se corre en la cuarta cifra
    sale = [energia(partir(np.fromfile(SALIDAS / f"fuerza{k}.f32", np.float32).astype(float))[0]).tolist() for k in range(3)]
    (SALIDAS / "fuerza_ref.json").write_text(json.dumps(sale), encoding="utf-8")
    # el mismo cambio de frecuencia que hace comun.abrir_audio
    c, a32 = av.AudioFrame.from_ndarray(np.fromfile(SALIDAS / "ruido48.f32", np.float32)[None], "flt", "mono"), av.AudioResampler("flt", "mono", 32000)
    c.sample_rate = 48000
    np.concatenate([q.to_ndarray().ravel() for q in a32.resample(c) + a32.resample(None)]).tofile(SALIDAS / "ruido32.f32")


def juntar_partes(cual, carpeta=MUNDO):
    d = json.loads((carpeta / f"{cual}.json").read_text(encoding="utf-8"))
    return b"".join((carpeta / p).read_bytes() for p in d["partes"])[:d.get("red")], d


def abrir(cual, carpeta=MUNDO):
    b, d = juntar_partes(cual, carpeta)
    o = onnxruntime.SessionOptions()
    o.intra_op_num_threads = 2
    return onnxruntime.InferenceSession(b, o, providers=["CPUExecutionProvider"]), d


def pesos():
    """Con cada peso puesto otra vez en su sitio tiene que quedar el modelo original, sin que falte ni sobre nada."""
    sale = {}
    for ruta in sorted(SALIDAS.glob("*_red.onnx")):
        b, _ = juntar_partes(ruta.name[:-9])
        m, original = onnx.load_from_string(ruta.read_bytes()), onnx.load_from_string(b)
        afuera = [i for i in m.graph.initializer if i.data_location == onnx.TensorProto.EXTERNAL]
        for i in afuera:
            x = {e.key: e.value for e in i.external_data}
            i.ClearField("external_data")
            i.data_location = onnx.TensorProto.DEFAULT
            i.raw_data = b[int(x["offset"]):int(x["offset"]) + int(x["length"])]
        for i in [*m.graph.initializer, *original.graph.initializer]:
            i.data_location = i.data_location                     # DEFAULT es lo mismo dicho o callado
        sale[ruta.name[:-9]] = {"afuera": len(afuera), "igual": m == original}
    print(json.dumps(sale))


def lugares():
    """[lat, lon, fecha] de cada sitio -> lugares.f32, una fila de probabilidades por sitio."""
    pedido = json.loads((SALIDAS / "lugares.json").read_text(encoding="utf-8"))
    Lugar().probabilidad(*zip(*pedido)).astype("<f4").tofile(SALIDAS / "lugares.f32")


def paridad():
    pedido = json.loads((SALIDAS / "paridad.json").read_text(encoding="utf-8"))
    c = json.loads((MUNDO / "calibracion.json").read_text(encoding="utf-8"))["sonido"]
    oido, d = abrir("oido")
    especies, g, sale = np.array(d["especies"]), Lugar().probabilidad(*([v] for v in pedido["sitio"]))[0], []
    otra = c | {"volumen": pedido["volumen"]}            # la misma cuenta con otro volumen
    for a in pedido["audios"]:
        fila = {}
        # las mismas muestras que uso la pagina, y aparte el archivo leido con ffmpeg
        for nombre, y in (("mismas", np.fromfile(SALIDAS / a["crudo"], np.float32)), ("ffmpeg", abrir_audio(a["archivo"], 300))):
            x, ini = ventanas(y, c["ventanas"])
            l = np.concatenate([oido.run(["logits"], {d["entrada"]: v[None]})[0] for v in x])
            l.astype("<f4").tofile(SALIDAS / f"{a['crudo'][:-4]}_{nombre}.l32")
            todos, de = partir(y)
            fuerza = energia(todos)[[int(np.abs(de - t).argmin()) for t in ini]]
            fila[nombre] = {"muestras": len(y), "inicios": ini.tolist(), "energia": fuerza.tolist()}
            for con, donde in (("sin", None), ("con", g)):
                fila[nombre][con] = contestar(l, especies, d["otras"], donde, c, fuerza=fuerza)
                fila[nombre][con + "_volumen"] = contestar(l, especies, d["otras"], donde, otra, fuerza=fuerza)
                fila[nombre][con]["tramos"] = [contestar(v[None], especies, d["otras"], donde, c, 1) for v in l]
        sale.append(fila)
    (SALIDAS / "referencia.json").write_text(json.dumps(sale), encoding="utf-8")


def fotos():
    """Lo que hace el servidor con cada foto: Ojo.mirar(), puntaje_foto() y lo demas, con la red que usa la pagina."""
    pedido = json.loads((SALIDAS / "fotos.json").read_text(encoding="utf-8"))
    c = json.loads((MUNDO / "calibracion.json").read_text(encoding="utf-8"))["foto"]
    ojo, d = abrir("ojo", Path(pedido["ojo"]))
    c |= {} if "comun" in d else {"comun_peso": 0}         # un modelo que no lo trae no lo cuenta
    especies, sale = np.array(d["especies"]), []
    ver = lambda foto, caja=None: ojo.run(["logits", "mapa"], {d["entrada"]: a_entrada([encuadrar(foto, caja)])})
    for ruta in pedido["fotos"]:
        foto = abrir_foto(ruta)
        l, mapa = ver(foto)
        caja = caja_del_ave(mapa[0], *foto.size)
        vistas = [l[0]] if caja is None else [l[0], ver(foto, caja)[0][0]]
        sale.append({"tamano": foto.size, "caja": caja, "logits": np.stack(vistas).round(4).tolist() if pedido.get("logits") else None,
                     **contestar(vistas, especies, None, None, c, 5, d["peso_recorte"], comun=d.get("comun") and np.array(d["comun"]))})
    (SALIDAS / "fotos_ref.json").write_text(json.dumps(sale), encoding="utf-8")


def ajuste(cuantas=60):
    """Cantos y fotos de verdad, de personas que validan (nunca del examen), con lo que contesta mundo/motor.py: los modelos en 32 bits y
    los archivos leidos con ffmpeg. Asi se ve si el celular contesta lo mismo que se midio."""
    import motor
    from bajar_sonidos import ruta_de
    from comun import DATOS, aves, leer
    from entrenar_oido import NUM, VALIDA, fecha_util
    from fotos import leer_lista, ruta_foto
    from medir_sonido import las_de
    azar, sale = np.random.default_rng(7), {"sonido": [], "foto": []}
    sitio = lambda x: ([(float(x["lat"]), float(x["lon"]))], fecha_util(x["fecha"])) if x["lat"] and x["lon"] else None
    oido = motor.MotorSonido()
    for tabla, parte, _ in VALIDA:
        filas = [x for x in las_de(tabla, parte) if sitio(x) and (r := ruta_de(x, RAIZ / "data" / "mundo_sonido")).exists() and r.stat().st_size < 4e6]
        for i in azar.permutation(len(filas))[:cuantas // 2]:
            x, ruta = filas[i], str(ruta_de(filas[i], RAIZ / "data" / "mundo_sonido"))
            sale["sonido"].append({"archivo": ruta, "real": NUM[x["especie"]], "sitio": [*sitio(x)[0][0], sitio(x)[1]],
                                   "sin": oido.responder(ruta), "con": oido.responder(ruta, sitio(x))})
    del oido
    if "foto" in motor.calibracion() and (MUNDO / "ojo.json").exists():
        motor.con_el_ojo_grande = lambda: False              # el de la pagina
        ojo, numero = motor.MotorFoto(), {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
        filas = [x for x in leer_lista(DATOS / "fotos_mundo.csv.gz", "ajuste") if ruta_foto(x).exists()]
        for i in azar.permutation(len(filas))[:cuantas]:
            x, ruta = filas[i], str(ruta_foto(filas[i]))
            sale["foto"].append({"archivo": ruta, "real": numero[x["especie"]], "sitio": [*sitio(x)[0][0], sitio(x)[1]],
                                 "sin": ojo.responder(ruta), "con": ojo.responder(ruta, sitio(x))})
    (SALIDAS / "ajuste.json").write_text(json.dumps(sale), encoding="utf-8")


if __name__ == "__main__":
    {"cuenta": cuenta, "pesos": pesos, "lugares": lugares, "paridad": paridad, "fotos": fotos, "ajuste": ajuste}[sys.argv[1]]()
