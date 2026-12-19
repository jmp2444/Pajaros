"""Las 23 aves del proyecto, con los nombres de la tabla de PLAN.md."""

SIN_AVE = "sin_ave"

_ZONAS = {
    "Calle": {
        "Turdus fuscater": "Mirla patinaranja",
        "Zonotrichia capensis": "Copetón",
        "Zenaida auriculata": "Torcaza",
        "Colibri coruscans": "Colibrí chillón",
        "Columba livia": "Paloma",
        "Troglodytes aedon": "Cucarachero",
        "Tyrannus melancholicus": "Sirirí",
        "Molothrus bonariensis": "Chamón",
        "Orochelidon murina": "Golondrina",
        "Spinus psaltria": "Jilguero aliblanco",
    },
    "Barrio y cerros": {
        "Diglossa humeralis": "Picaflor negro",
        "Diglossa sittoides": "Picaflor canela",
        "Mimus gilvus": "Sinsonte",
        "Pyrocephalus rubinus": "Petirrojo",
        "Vanellus chilensis": "Alcaraván",
        "Thraupis episcopus": "Azulejo",
    },
    "Sabana": {
        "Synallaxis subpudica": "Chamicero",
        "Elaenia frantzii": "Elaenia montañera",
        "Piranga rubra": "Piranga abejera",
        "Spinus spinescens": "Chisga andina",
    },
    "Con historia": {
        "Icterus chrysater": "Toche",
        "Rallus semiplumbeus": "Tingua bogotana",
        "Cistothorus apolinari": "Cucarachero de pantano",
    },
}

ZONAS = {z: list(aves) for z, aves in _ZONAS.items()}
_COMUNES = {c: n for aves in _ZONAS.values() for c, n in aves.items()}
AVES = sorted(_COMUNES)

# Categoría de amenaza provisional (UICN vía iNaturalist), hasta que llegue fichas.json
AMENAZA_PROVISIONAL = {"Rallus semiplumbeus": "VU", "Cistothorus apolinari": "EN"}

# Aves que nunca se entrenan: sirven para mostrar "No la conozco"
DESCONOCIDAS = {
    "Momotus aequatorialis": "Barranquero",
    "Ortalis columbiana": "Guacharaca colombiana",
    "Ramphastos ambiguus": "Tucán",
}


def nombre_comun(cientifico: str) -> str:
    if cientifico == SIN_AVE:
        return "Ningún ave (ruido de ciudad)"
    return _COMUNES.get(cientifico) or DESCONOCIDAS.get(cientifico) or cientifico


def zona(cientifico: str) -> str | None:
    for z, aves in ZONAS.items():
        if cientifico in aves:
            return z
    return None
