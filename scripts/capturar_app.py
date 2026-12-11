"""
Script   : capturar_app.py
Projeto  : viabilidade-imobiliaria
Autor    : Fernando da Costa Schneider
Descrição: Captura a tela do app para o README. Usado pelo workflow "imagens"
           do GitHub Actions; também roda localmente com o app aberto.

Uso:
    streamlit run app/streamlit_app.py          (em outro terminal)
    python scripts/capturar_app.py --url http://localhost:8501 --saida docs/img/app_visao_geral.png
"""

from __future__ import annotations

import argparse
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Error as ErroPlaywright
from playwright.sync_api import sync_playwright


def esperar_servidor(url: str, limite_s: int = 90) -> None:
    """Aguarda o app responder antes de abrir o navegador."""
    fim = time.time() + limite_s
    while time.time() < fim:
        try:
            with urllib.request.urlopen(url, timeout=5) as resposta:
                if resposta.status == 200:
                    return
        except OSError:
            pass
        time.sleep(2)
    raise TimeoutError(f"o app não respondeu em {limite_s}s: {url}")


def abrir_navegador(pw):
    """Usa o Google Chrome instalado; se não houver, o Chromium do Playwright."""
    try:
        return pw.chromium.launch(channel="chrome")
    except ErroPlaywright:
        return pw.chromium.launch()


def main() -> int:
    parser = argparse.ArgumentParser(description="Captura de tela do app de viabilidade")
    parser.add_argument("--url", default="http://localhost:8501")
    parser.add_argument("--saida", default="docs/img/app_visao_geral.png")
    args = parser.parse_args()

    try:
        esperar_servidor(args.url)
    except TimeoutError as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 2

    saida = Path(args.saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        navegador = abrir_navegador(pw)
        pagina = navegador.new_page(viewport={"width": 1440, "height": 1000})
        pagina.goto(args.url, wait_until="networkidle")
        pagina.wait_for_selector("text=Resultado do projeto", timeout=60_000)
        pagina.wait_for_timeout(4_000)
        if pagina.locator("[data-testid='stException']").count():
            print("ERRO: o app exibiu uma exceção; captura cancelada", file=sys.stderr)
            navegador.close()
            return 3
        pagina.screenshot(path=str(saida))
        navegador.close()
    print(f"Captura gravada em {saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
