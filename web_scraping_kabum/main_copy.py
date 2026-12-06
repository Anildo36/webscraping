
import requests
import pandas as pd
import time
import json
import re
import argparse

from bs4 import BeautifulSoup
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin


# ==========================================
# CONFIGURAÇÕES
# ==========================================

BASE_URL = "https://www.kabum.com.br"
URL_CATEGORIA = "https://www.kabum.com.br/computadores"

PASTA_DATA = Path("data")
ARQUIVO_CSV = PASTA_DATA / "produtos.csv"

INTERVALO_REQUISICOES = 5
TIMEOUT = 20

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9"
}


# ==========================================
# HTML DE DEMONSTRAÇÃO
# ==========================================

HTML_DEMONSTRACAO = """
<html>
<body>

<div class="produto">
    <h2>Notebook Lenovo IdeaPad 3</h2>
    <span class="marca">Lenovo</span>
    <span class="preco">R$ 2.499,90</span>
    <span class="preco-original">R$ 2.999,90</span>
    <span class="avaliacao">4.8</span>
    <span class="quantidade-avaliacoes">150</span>
    <a href="/produto/notebook-lenovo">Ver produto</a>
</div>

<div class="produto">
    <h2>Mouse Gamer Logitech G203</h2>
    <span class="marca">Logitech</span>
    <span class="preco">R$ 99,90</span>
    <span class="preco-original">R$ 129,90</span>
    <span class="avaliacao">4.7</span>
    <span class="quantidade-avaliacoes">320</span>
    <a href="/produto/mouse-logitech">Ver produto</a>
</div>

<div class="produto">
    <h2>Monitor Gamer LG Ultragear</h2>
    <span class="marca">LG</span>
    <span class="preco">R$ 899,90</span>
    <span class="preco-original">R$ 1.099,90</span>
    <span class="avaliacao">4.9</span>
    <span class="quantidade-avaliacoes">85</span>
    <a href="/produto/monitor-lg">Ver produto</a>
</div>

</body>
</html>
"""


# ==========================================
# FUNÇÕES AUXILIARES
# ==========================================

def converter_preco(valor):
    """Converte preços brasileiros para números."""

    if valor is None:
        return None

    if isinstance(valor, (int, float)):
        return float(valor)

    valor = str(valor)
    valor = re.sub(r"[^\d,.-]", "", valor)

    if not valor:
        return None

    valor = valor.replace(".", "").replace(",", ".")

    try:
        return float(valor)
    except ValueError:
        return None


def obter_texto(elemento):
    """Retorna o texto de um elemento HTML."""

    if elemento:
        return elemento.get_text(" ", strip=True)

    return None


def obter_marca(marca):
    """Trata marcas representadas como texto ou objeto JSON."""

    if isinstance(marca, dict):
        return marca.get("name")

    return marca


# ==========================================
# EXTRAÇÃO JSON-LD
# ==========================================

def localizar_produtos_json(dados):
    """Localiza produtos em estruturas JSON-LD."""

    produtos = []

    if isinstance(dados, list):
        for item in dados:
            produtos.extend(localizar_produtos_json(item))

    elif isinstance(dados, dict):

        tipo = dados.get("@type", [])

        if isinstance(tipo, str):
            tipo = [tipo]

        if "Product" in tipo:
            produtos.append(dados)

        else:
            for chave in ("@graph", "itemListElement", "mainEntity"):
                if chave in dados:
                    produtos.extend(
                        localizar_produtos_json(dados[chave])
                    )

    return produtos


def extrair_json_ld(soup, categoria):
    """Extrai informações de produtos via JSON-LD."""

    produtos = []

    scripts = soup.find_all(
        "script",
        type="application/ld+json"
    )

    for script in scripts:

        try:
            dados = json.loads(script.string or script.get_text())
            encontrados = localizar_produtos_json(dados)

            for item in encontrados:

                oferta = item.get("offers", {})

                if isinstance(oferta, list):
                    oferta = oferta[0] if oferta else {}

                if not isinstance(oferta, dict):
                    oferta = {}

                preco = converter_preco(
                    oferta.get("price")
                )

                preco_original = converter_preco(
                    oferta.get("highPrice")
                )

                if preco_original is None:
                    preco_original = converter_preco(
                        oferta.get("priceSpecification", {}).get(
                            "price"
                        )
                    )

                avaliacao = item.get("aggregateRating", {})

                if not isinstance(avaliacao, dict):
                    avaliacao = {}

                preco_desconto = None

                if preco and preco_original and preco_original > 0:
                    preco_desconto = round(
                        (1 - preco / preco_original) * 100,
                        2
                    )

                url = item.get("url")

                if url:
                    url = urljoin(BASE_URL, url)

                produtos.append({
                    "nome": item.get("name"),
                    "categoria": item.get(
                        "category", categoria
                    ),
                    "marca": obter_marca(item.get("brand")),
                    "preco_atual": preco,
                    "preco_original": preco_original,
                    "percentual_desconto": preco_desconto,
                    "avaliacao": avaliacao.get("ratingValue"),
                    "quantidade_avaliacoes": avaliacao.get(
                        "reviewCount",
                        avaliacao.get("ratingCount")
                    ),
                    "url": url,
                    "data_coleta": datetime.now().strftime(
                        "%Y-%m-%d %H:%M:%S"
                    )
                })

        except (json.JSONDecodeError, AttributeError, TypeError):
            continue

    return produtos


# ==========================================
# EXTRAÇÃO HTML
# ==========================================

def extrair_html(soup, categoria):
    """
    Extrai produtos por seletores HTML genéricos.

    Os seletores precisam ser ajustados após a inspeção
    da estrutura atual da página.
    """

    produtos = []

    seletores = [
        "div.produto",
        "[data-testid*='product']",
        "[class*='productCard']",
        "[class*='ProductCard']"
    ]

    elementos = []

    for seletor in seletores:
        elementos = soup.select(seletor)

        if elementos:
            break

    for elemento in elementos:

        nome = (
            obter_texto(elemento.select_one("h2"))
            or obter_texto(elemento.select_one("h3"))
        )

        if not nome:
            continue

        marca = obter_texto(
            elemento.select_one(".marca")
        )

        preco = converter_preco(
            obter_texto(elemento.select_one(".preco"))
        )

        preco_original = converter_preco(
            obter_texto(
                elemento.select_one(".preco-original")
            )
        )

        avaliacao = obter_texto(
            elemento.select_one(".avaliacao")
        )

        quantidade = obter_texto(
            elemento.select_one(".quantidade-avaliacoes")
        )

        link = elemento.select_one("a[href]")

        url = None

        if link:
            url = urljoin(BASE_URL, link.get("href"))

        desconto = None

        if preco and preco_original and preco_original > 0:
            desconto = round(
                (1 - preco / preco_original) * 100,
                2
            )

        produtos.append({
            "nome": nome,
            "categoria": categoria,
            "marca": marca,
            "preco_atual": preco,
            "preco_original": preco_original,
            "percentual_desconto": desconto,
            "avaliacao": converter_preco(avaliacao),
            "quantidade_avaliacoes": quantidade,
            "url": url,
            "data_coleta": datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        })

    return produtos


# ==========================================
# REQUISIÇÃO HTTP
# ==========================================

def acessar_pagina(url):
    """Realiza uma requisição HTTP controlada."""

    try:

        resposta = requests.get(
            url,
            headers=HEADERS,
            timeout=TIMEOUT
        )

        resposta.raise_for_status()

        return resposta.text

    except requests.exceptions.Timeout:
        print("Erro: tempo limite da requisição excedido.")

    except requests.exceptions.HTTPError as erro:
        print(f"Erro HTTP: {erro}")

    except requests.exceptions.RequestException as erro:
        print(f"Erro na requisição: {erro}")

    return None


# ==========================================
# COLETA DOS PRODUTOS
# ==========================================

def coletar_produtos(url, categoria, demonstracao=False):

    print("\nIniciando coleta de produtos...")

    if demonstracao:

        html = HTML_DEMONSTRACAO
        print("Utilizando HTML de demonstração.")

    else:

        html = acessar_pagina(url)

        if not html:
            print("Não foi possível acessar a página.")
            return []

        time.sleep(INTERVALO_REQUISICOES)

    soup = BeautifulSoup(html, "lxml")

    # Primeira tentativa: dados estruturados JSON-LD
    produtos = extrair_json_ld(soup, categoria)

    # Segunda tentativa: elementos HTML
    if not produtos:
        print("JSON-LD não encontrou produtos.")
        print("Tentando extrair informações do HTML...")

        produtos = extrair_html(soup, categoria)

    # Remove duplicidades por URL ou nome
    produtos_unicos = []
    identificadores = set()

    for produto in produtos:

        identificador = (
            produto.get("url")
            or produto.get("nome")
        )

        if identificador and identificador not in identificadores:
            identificadores.add(identificador)
            produtos_unicos.append(produto)

    print(f"Produtos encontrados: {len(produtos_unicos)}")

    return produtos_unicos


# ==========================================
# EXPORTAÇÃO CSV
# ==========================================

def salvar_csv(produtos):

    if not produtos:
        print("Nenhum produto disponível para exportação.")
        return

    PASTA_DATA.mkdir(
        parents=True,
        exist_ok=True
    )

    df = pd.DataFrame(produtos)

    df.to_csv(
        ARQUIVO_CSV,
        index=False,
        encoding="utf-8-sig"
    )

    print("\nArquivo CSV gerado com sucesso!")
    print(f"Local: {ARQUIVO_CSV}")

    print("\nPrévia dos dados:")
    print(df.head())

    print("\nEstatísticas de preços:")
    print(df["preco_atual"].describe())


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

def main():

    parser = argparse.ArgumentParser(
        description="Web Scraping de produtos KaBuM!"
    )

    parser.add_argument(
        "--url",
        default=URL_CATEGORIA,
        help="URL da categoria de produtos"
    )

    parser.add_argument(
        "--categoria",
        default="Computadores",
        help="Nome da categoria"
    )

    parser.add_argument(
        "--demo",
        action="store_true",
        help="Executa utilizando HTML local de demonstração"
    )

    args = parser.parse_args()

    produtos = coletar_produtos(
        url=args.url,
        categoria=args.categoria,
        demonstracao=args.demo
    )

    salvar_csv(produtos)

    print("\nProcesso finalizado!")


if __name__ == "__main__":
    main()
