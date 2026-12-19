from bajar_fotos import elegir_foto, licencia_valida


def test_licencias():
    assert licencia_valida("cc-by-nc") and licencia_valida("CC0")
    assert not licencia_valida("cc-by-nd") and not licencia_valida(None)


def test_elegir_foto_salta_licencias_cerradas():
    obs = [{"uri": "https://inat/o/1", "photos": [{"license_code": "cc-by-nd", "url": "https://s/1/square.jpg", "attribution": "(c) A"}]},
           {"uri": "https://inat/o/2", "photos": [{"license_code": "cc-by", "url": "https://s/2/square.jpg", "attribution": "(c) B"}]}]
    f = elegir_foto(obs)
    assert f == {"url": "https://s/2/large.jpg", "autor": "(c) B", "licencia": "cc-by", "pagina": "https://inat/o/2"}


def test_sin_fotos_validas():
    assert elegir_foto([]) is None
    assert elegir_foto([{"uri": "u", "photos": [{"license_code": None, "url": "https://s/square.jpg"}]}]) is None
