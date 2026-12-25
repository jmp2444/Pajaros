"""Pasa las cifras a los README. Nadie copia numeros a mano.

Cada documento tiene un bloque entre <!-- resultados --> y <!-- fin resultados -->. Aqui se vuelve a escribir con lo que hay en
mundo/resultados/: sonido.json, foto.json y foto_grande.json (los examenes), bogota.json (medir_bogota.py) y especies.json (contar_especies.py).
Los numeros sueltos van en medio del texto entre <!--=nombre--> y <!--=-->. Los de con cuanto se entreno salen de las cabezas.

Uso: python mundo/escribir_resultados.py
"""
import json
import re

import numpy as np

from calibrar import RESULTADOS
from comun import RAIZ, aves
from decidir import CABEZA_SONIDO, CABEZAS_FOTO

ABRE, CIERRA = "<!-- resultados -->", "<!-- fin resultados -->"
REGIONES = {"Colombia": "Colombia", "Suramerica": "Suramérica", "Norteamerica": "Norteamérica, Centroamérica y el Caribe", "Europa": "Europa",
            "Africa": "África", "Asia": "Asia", "Oceania": "Oceanía"}
GRUPOS = {"canto": "Canto", "foto, pagina": "Foto, en la página", "foto, computador": "Foto, en el computador",
          "canto o foto, pagina": "Canto o foto, en la página", "canto o foto, computador": "Canto o foto, en el computador"}
NO_SON = {"prueba_no_aves": "cantos de ranas, insectos y mamíferos", "prueba_ruido": "ruidos de casa y de calle", "COCO": "fotos de cosas, gente y animales de casa",
          "Amphibia": "fotos de ranas", "Insecta": "fotos de insectos", "Arachnida": "fotos de arañas", "Mammalia": "fotos de mamíferos",
          "Mollusca": "fotos de caracoles y otros moluscos", "Plantae": "fotos de plantas", "Actinopterygii": "fotos de peces", "Reptilia": "fotos de reptiles",
          "Fungi": "fotos de hongos"}


def mil(n):
    return f"{n:,}".replace(",", ".")


def uno(x):
    return f"{x:.1f}".replace(".", ",")


def pct(x, signo=True):
    return uno(100 * x) + " %" * signo


def redondo(x):
    return f"{100 * x:.0f} %"


def entre(ic):
    return f"({pct(ic[0], False)} a {pct(ic[1], False)})"


def puntos(ic):
    return " y ".join(("+" if x >= 0 else "−") + uno(abs(100 * x)) for x in ic)


def tabla(titulos, filas):
    return ["| " + " | ".join(titulos) + " |", "|" + "---|" * len(titulos), *("| " + " | ".join(f) + " |" for f in filas), ""]


def examenes(r):
    """[(nombre, resultado)] de cada examen, en el orden en que se cuentan."""
    sale = [("Canto, parejo", r["sonido"]["parejo"]), ("Canto, aves comunes", r["sonido"]["comunes"])]
    for clave, donde in (("foto", "Foto en la página"), ("foto_grande", "Foto en el computador")):
        if clave in r:
            sale += [(donde, r[clave]), (f"{donde}, especies raras", r[clave]["raras"])]
    return sale


def con_que_se_entreno():
    """{nombre: numero ya escrito} de lo que va en medio del texto."""
    with np.load(CABEZA_SONIDO) as z:
        sale = {"cantos": mil(len(z["entreno"]))}
    for red, ruta in CABEZAS_FOTO.items():
        if ruta.exists():
            with np.load(ruta) as z:
                n, vivas = z["fotos"], np.array([x["extinta"] == "0" for x in aves()])
                sale |= {f"fotos_{red}": mil(len(z["entreno"])), f"especies_{red}": mil(int((n > 0).sum())), f"mediana_{red}": mil(int(np.median(n[vivas]))),
                         f"sin_fotos_{red}": mil(int((n[vivas] == 0).sum()))}
    return sale


def sueltos(texto, valores):
    """Cambia cada numero suelto. Uno que no se sepa cual es, es un error de quien escribio el texto."""
    return re.sub(r"<!--=(\w+)-->.*?<!--=-->", lambda m: f"<!--={m[1]}-->{valores[m[1]]}<!--=-->", texto)


def cuantas_reconoce(e):
    """La frase que resume todo y su tabla. e: especies.json"""
    m = e["mundo"]
    k = "canto o foto, computador" if "canto o foto, computador" in m else "canto o foto, pagina"
    c, p, vivas = m[k], m["canto o foto, pagina"], m["vivas"]
    sale = [f"**Reconoció {mil(c['una vez'])} especies de aves**, el {redondo(c['una vez'] / vivas)} de las {mil(vivas)} que viven hoy: las acertó de primera, al menos "
            f"una vez, con cantos y fotos recientes de personas que no entrenaron nada de esa especie, y sabiendo dónde y cuándo se tomaron. En {mil(c['la mitad'])} acertó la mitad de "
            f"las veces o más. Sin decirle el lugar son {mil(c['una vez, sin lugar'])} y {mil(c['la mitad, sin lugar'])}."
            + (f" En la página, que no usa la red grande, son {mil(p['una vez'])} y {mil(p['la mitad'])} con lugar." if p is not c else "")
            + f" De {mil(c['una o dos pruebas'])} solo había una o dos pruebas."
            + f" Otras {mil(vivas - c['probada'])} no quedaron en ningún examen: de la mayoría no hay un canto ni una foto reciente de alguien que no haya entrenado.", ""]
    filas = []
    for lugar in ("mundo", "Colombia"):
        for g, nombre in GRUPOS.items():
            if g in e[lugar] and (lugar == "mundo" or g.startswith("canto o foto")):
                x = e[lugar][g]
                filas.append([nombre + (", aves de Colombia" if lugar == "Colombia" else ""), mil(x["probada"]),
                              *(f"{mil(x[q])} ({redondo(x[q] / x['probada'])})" for q in ("una vez", "la mitad", "una vez, sin lugar"))])
    return sale, tabla(["Con qué", "Especies con prueba", "Acertó alguna vez", "Acertó la mitad o más", "Alguna vez, sin lugar"], filas)


def aciertos(r):
    def fila(nombre, muestras, especies, con, sin):
        return [nombre, mil(muestras), mil(especies), f"**{pct(con['por_especie'])}** {entre(con['ic95']['por_especie'])}", pct(con["por_especie5"]),
                f"{pct(con['gente'])} {entre(con['ic95']['gente'])}", pct(sin["por_especie"]), pct(sin["gente"])]
    filas = []
    for nombre, x in examenes(r):
        con, sin = x["con_lugar"], x["sin_lugar"]
        filas.append(fila(nombre, x["muestras"], x["especies"], con, sin))
        if "raras" in x:
            con, sin = con["desde_agosto"], sin["desde_agosto"]
            filas.append(fila(f"{nombre}, solo tomadas desde agosto", con["n"], con["especies"], con, sin))
    return tabla(["Examen", "Muestras", "Especies", "Por especie", "Entre las 5 primeras", "Como lo hace la gente", "Por especie, sin lugar", "Como la gente, sin lugar"], filas)


def por_region(r):
    """En las fotos van juntos los dos examenes: cada especie esta en uno solo, y asi pesan igual las raras."""
    def celda(partes, k, que):
        van = [x["regiones"][k] for x in partes if k in x["regiones"]]
        n, especies = (sum(x[c] for x in van) for c in ("n", "especies"))
        return "sin datos" if n < 30 else f"{pct(sum(x['por_especie'] * x['especies'] for x in van) / especies)} de {mil(especies)} especies, {mil(n)} {que}"
    van = [("Canto", [r["sonido"]["parejo"]], "grabaciones"), *((n, [r[k], r[k]["raras"]], "fotos") for k, n in (("foto", "Foto, página"), ("foto_grande", "Foto, computador")) if k in r)]
    return tabla(["Región", *(n for n, _, _ in van)], [[nombre, *(celda(partes, k, que) for _, partes, que in van)] for k, nombre in REGIONES.items()])


def confianza(r):
    """Para lo que sube la gente se usa el examen de aves comunes; para "cada especie pesa igual", el parejo."""
    fotos = [(n, r[k], r[k]) for k, n in (("foto", "Foto, página"), ("foto_grande", "Foto, computador")) if k in r]
    van = [("Canto", r["sonido"]["comunes"], r["sonido"]["parejo"]), *fotos]
    return tabla(["Con el lugar puesto", *(n for n, _, _ in van)], [
        ["De lo que la gente sube, responde \"ave\" sin dudar en", *(pct(x["con_lugar"]["dice_ave_gente"]) for _, x, _ in van)],
        ["Y entonces acierta", *(pct(x["con_lugar"]["acierta_si_dice_ave_gente"]) for _, x, _ in van)],
        ["Si cada especie pesa igual, responde \"ave\" en", *(pct(x["con_lugar"]["dice_ave_especie"]) for _, _, x in van)],
        ["Y entonces acierta", *(pct(x["con_lugar"]["acierta_si_dice_ave_especie"]) for _, _, x in van)],
        ["Aves de las que dice \"no es un ave\"", *(pct(x["no_ave"]["aves_rechazadas"]) for _, _, x in van)],
        ["Aves de las que dice \"no la conozco\"", *(pct(x["con_lugar"]["estados"].get("no la conozco", 0) / sum(x["con_lugar"]["estados"].values())) for _, _, x in van)]])


def lo_que_no_es_ave(r):
    """Cuantas veces cae en decir un ave donde no hay."""
    sale = []
    for x in (r["sonido"]["parejo"], r["foto"]):
        for k, e in x["no_ave"].items():
            if k != "aves_rechazadas":
                dijo = e.get("ave", 0) + e.get("quiza", 0)
                sale.append([NO_SON[k][:1].upper() + NO_SON[k][1:], mil(sum(e.values())), pct(dijo / sum(e.values())), pct(e.get("ave", 0) / sum(e.values()))])
    return tabla(["Lo que no es un ave, sin decir el lugar", "Pruebas", "Dijo un ave, segura o quizá", "Dijo un ave segura"], sale)


def contra(r, otro):
    """Nosotros contra una de las redes de partida, sin contar los rechazos. otro: birdnet o bioclip."""
    van = [("Canto, parejo", r["sonido"]["parejo"], ("por_especie", "gente")), ("Canto, aves comunes", r["sonido"]["comunes"], ("gente",))] if otro == "birdnet" else [
        ("Foto, parejo", r["foto_grande"], ("por_especie", "gente")), ("Foto, especies raras", r["foto_grande"]["raras"], ("por_especie",))]
    sale = []
    for nombre, x, medidas in van:
        for q in medidas:
            for modo in ("con_lugar", "sin_lugar"):
                a, b = x[modo]["sin_rechazar"], x[f"{otro}_{modo}"]
                sale.append([f"{nombre}, {'por especie' if q == 'por_especie' else 'como lo hace la gente'}, {modo.replace('_', ' ')}", pct(a[q]), pct(b[q]),
                             f"entre {puntos(b['le_ganamos_ic95'][q])}"])
    return tabla(["Examen", "Con lo nuestro", {"birdnet": "BirdNET+ solo", "bioclip": "BioCLIP 2.5 solo"}[otro], "Diferencia en puntos (95 %)"], sale)


def contra_la_hackathon(r):
    """El modelo de 23 aves y este, con las mismas grabaciones de campo."""
    if "bogota" not in r:
        return []
    b = r["bogota"]
    fila = lambda nombre, k: [nombre, f"**{pct(b[k]['top1'])}** {entre(b[k]['ic95'])}", pct(b[k]["top3"]), pct(b[k]["por_especie"])]
    return ["### Frente al modelo de la hackathon", "",
            f"Las grabaciones de campo de Bogotá con que se midió el modelo de 23 aves: {mil(b['grabaciones'])}, de {b['especies']} especies y {b['personas']} personas; una sola hizo {mil(b['de_una_persona'])}. Quedaron fuera las {b['quitadas']} "
            "que este modelo usó para entrenar o calibrar. Aquí los dos contestan siempre un ave, sin rechazos. Es una referencia y no un examen limpio: casi todas son de antes de abril "
            "de 2026, y las redes de partida pudieron oírlas al entrenarse.", "",
            *tabla(["Modelo", "Acierta de primera", "Entre las 3 primeras", "Por especie"], [
                fila("El de la hackathon, entre 23 aves", "hackathon"), fila("Este, entre las mismas 23", "entre_23"),
                fila("Este, entre las 11.131", "entre_todas"), fila("Este, entre las 11.131, diciendo que es en Bogotá", "entre_todas_en_bogota")])]


def completo(r, e):
    frase, cuentas = cuantas_reconoce(e)
    comunes = r["sonido"]["comunes"]["con_lugar"]["en_la_lista"]
    return [*frase, *cuentas, "### Qué tan seguido acierta", "", "La respuesta de primera, con el lugar puesto y entre paréntesis el intervalo de 95 %. \"Por especie\": todas pesan igual, y fallar en una rara "
            "cuesta lo mismo que en una común. \"Como lo hace la gente\": cada especie pesa lo que pesa entre lo que se sube.", "", *aciertos(r),
            f"En una grabación suelen cantar varias aves y la persona anotó una sola. La página también dice qué oye en cada momento: ahí aparece la anotada en el {pct(comunes['gente'])} "
            f"de las grabaciones de aves comunes, en listas de {uno(comunes['aves_por_lista'])} aves en promedio.", "",
            *contra_la_hackathon(r), "### Por región", "", "Aciertos por especie, con el lugar puesto. En las fotos van juntos el examen parejo y el de especies raras.", "", *por_region(r), "### Cuándo creerle", "", *confianza(r), *lo_que_no_es_ave(r),
            "### Cuánto aporta lo nuestro", "", "Las mismas pruebas y el mismo lugar, sin lo que entrenamos. Aquí no se cuentan los rechazos.", "",
            "**Canto.** BirdNET+ V3.0.1 completo, sin nuestra capa ni Perch. No es la app de BirdNET, que tiene sus propios ajustes.", "", *contra(r, "birdnet"),
            *(["**Foto, en el computador.** BioCLIP 2.5 sin nuestra capa, que escoge la especie cuyo nombre se parece más a la foto, contra esa misma red con "
               "nuestra capa y junto al ojo de la página.", "",
               *contra(r, "bioclip")] if "foto_grande" in r else [])]


def corto(r, e):
    frase, cuentas = cuantas_reconoce(e)
    return [*frase, *cuentas, "Qué tan seguido acierta de primera, con el lugar puesto y entre paréntesis el intervalo de 95 %:", "", *aciertos(r), *contra_la_hackathon(r)]


DOCUMENTOS = {RAIZ / "mundo" / "README.md": completo, RAIZ / "README.md": corto, RAIZ / "huggingface" / "mundo" / "README.md": corto}


def poner(texto, bloque):
    """Cambia lo que hay entre las dos marcas."""
    assert ABRE in texto and CIERRA in texto, "faltan las marcas de los resultados"
    return re.sub(re.escape(ABRE) + ".*?" + re.escape(CIERRA), lambda _: "\n".join([ABRE, *bloque, CIERRA]), texto, flags=re.S)


def main():
    viejo = [p.name for p in RESULTADOS.glob("*.json") if p.stat().st_mtime > (RESULTADOS / "especies.json").stat().st_mtime]
    if viejo:
        raise SystemExit(f"La cuenta de especies es anterior a {', '.join(viejo)}: falta correr contar_especies.py")
    leer = lambda n: json.loads((RESULTADOS / f"{n}.json").read_text(encoding="utf-8"))
    r, e, n = {n: leer(n) for n in ("sonido", "foto", "foto_grande", "bogota") if (RESULTADOS / f"{n}.json").exists()}, leer("especies"), con_que_se_entreno()
    for ruta, escribe in DOCUMENTOS.items():
        if ruta.exists():
            ruta.write_text(sueltos(poner(ruta.read_text(encoding="utf-8"), escribe(r, e)), n), encoding="utf-8", newline="\n")
            print("al dia:", ruta.relative_to(RAIZ))


if __name__ == "__main__":
    main()
