"""Lista sonidos que NO son de aves para probar que el modelo sepa callarse: ranas, insectos y mamiferos.

Grabaciones de iNaturalist hechas desde el 1 de abril de 2026, con licencia abierta y grado de investigacion.
Mismo reparto por persona que la prueba de aves. Deja mundo/datos/prueba_no_aves.csv.

Uso: python mundo/listar_no_aves.py
"""
import random
import time

from listar_sonido import CAMPOS, DATOS, DESDE, HASTA, LICENCIAS, guardar, parte_de, pedir

GRUPOS = {"Amphibia": 220, "Insecta": 220, "Mammalia": 160}        # cuantos por parte


def main():
    azar, sale = random.Random(42), []
    for grupo, tope in GRUPOS.items():
        filas, vistos = [], set()
        for pagina in range(1, 11):
            d = pedir("https://api.inaturalist.org/v2/observations", {
                "iconic_taxa": grupo, "sounds": "true", "quality_grade": "research", "sound_license": LICENCIAS,
                "d1": DESDE, "d2": HASTA, "per_page": 200, "page": pagina, "order_by": "id", "order": "desc",
                "fields": "(id:!t,observed_on:!t,location:!t,taxon:(id:!t,name:!t),user:(login:!t),"
                          "sounds:(id:!t,file_url:!t,license_code:!t))"})
            for o in d["results"]:
                son = next((s for s in o.get("sounds", []) if s.get("file_url") and s.get("license_code")), None)
                clave = (o["user"]["login"], o["taxon"]["name"], o.get("observed_on"))
                if not son or clave in vistos:
                    continue
                vistos.add(clave)
                lat, lon = (o.get("location") or ",").split(",")[:2]
                filas.append({"id": f"IN{son['id']}", "fuente": "inaturalist", "especie": o["taxon"]["name"],
                              "especie_fuente": o["taxon"]["name"], "inat_taxon": o["taxon"]["id"], "tipo": grupo,
                              "autor": o["user"]["login"], "fecha": o.get("observed_on", ""), "lat": lat, "lon": lon,
                              "licencia": son["license_code"], "url": son["file_url"],
                              "pagina": f"https://www.inaturalist.org/observations/{o['id']}",
                              "parte": parte_de(o["user"]["login"])})
            time.sleep(0.8)
        azar.shuffle(filas)
        for parte in ("ajuste", "examen"):
            personas, quedan = {}, []
            for x in filas:
                if x["parte"] == parte:
                    personas[x["autor"]] = personas.get(x["autor"], 0) + 1
                    if personas[x["autor"]] <= 4:
                        quedan.append(x)
            sale += quedan[:tope]
            print(f"{grupo} {parte}: {len(quedan[:tope])} sonidos, {len({x['especie'] for x in quedan[:tope]})} especies")
    guardar(DATOS / "prueba_no_aves.csv", sale, ["parte", "especie", *CAMPOS])


if __name__ == "__main__":
    main()
