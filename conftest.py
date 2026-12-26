"""Las pruebas marcadas "real" abren los modelos y archivos de verdad: tardan, piden memoria y solo corren con --real."""
import pytest


def pytest_addoption(parser):
    parser.addoption("--real", action="store_true", help="corre tambien las que usan los modelos de verdad")


def pytest_configure(config):
    config.addinivalue_line("markers", "real: usa los modelos y los archivos de verdad")


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--real"):
        for x in items:
            if "real" in x.keywords:
                x.add_marker(pytest.mark.skip(reason="pide --real"))
