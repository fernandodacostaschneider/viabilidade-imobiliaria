"""
Testes   : interface Streamlit (execução simulada com AppTest)
Projeto  : viabilidade-imobiliaria
Autor    : Fernando da Costa Schneider
"""

from pathlib import Path

import pytest

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")


def test_app_abre_sem_erro_e_mostra_indicadores():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    rotulos = [m.label for m in at.metric]
    assert "VGV" in rotulos
    assert "TIR do projeto (real a.a.)" in rotulos


def test_app_avisa_premissa_inconsistente():
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.number_input(key="ato").set_value(60.0).run()
    at.number_input(key="mensais").set_value(60.0).run()  # ato + mensais > 100%
    assert not at.exception
    assert any("Premissas inconsistentes" in e.value for e in at.error)
