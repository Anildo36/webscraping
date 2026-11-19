"""
Web Scraping didático de produtos do KaBuM!
- Prioriza dados estruturados JSON-LD (Schema.org), quando disponíveis.
- Usa seletores HTML genéricos como alternativa.
- Não executa JavaScript, não contorna CAPTCHA ou bloqueios.
"""

import argparse
import json
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup


COLUNAS = [
    "nome_produto", "categoria", "marca", "preco_atual", "preco_original",
    "desconto_percentual", "avaliacao", "quantidade_avaliacoes",
    "url_produto", "data_hora_coleta"
]

USER_AGENT = (
    "Mozilla/5.0 (compatible; ProjetoEducacionalWebScraping/1.0; "
    "+https://example.org/bot-info)"
)


def limpar_preco(valor):
    """Converte valores como 'R$ 1.299,90' em número decimal."""
    if valor is None:
        return None
    if isinstance(valor, (int, float)):
        return float(valor)

    texto = str(valor).strip()
    texto = texto.replace("R$", "").replace("\xa0", " ").strip()
    texto = re.sub(r"[^\d,.\-]", "", texto)

    if not texto:
        return None

    # Formato brasileiro: 1.299,90
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        return float(texto)
    except ValueError:
        return None


def primeiro_valor(*valores):
    for valor in valores:
        if valor not in (None, "", [], {}):
            return valor
    return None


def percorrer_jsonld(objeto):
    """Percorre listas e estruturas @graph para localizar objetos Product."""
    if isinstance(objeto, list):
        for item in objeto:
            yield from percorrer_jsonld(item)
    elif isinstance(objeto, dict):
        tipos = objeto.get("@type", [])
        if isinstance(tipos, str):
            tipos = [tipos]
        if any(t in ("Product", "ProductGroup") for t in tipos):
            yield objeto
        for chave, valor in objeto.items():
            if chave in ("@graph", "itemListElement", "mainEntity", "hasVariant"):
                yield from percorrer_jsonld(valor)


def extrair_jsonld(soup, url_pagina, categoria_informada):
    produtos = []
    vistos = set()

    for script in soup.select('script[type="application/ld+json"]'):
        try:
            dados = json.loads(script.string or script.get_text())
        except (json.JSONDecodeError, TypeError):
            continue

        for item in percorrer_jsonld(dados):
            nome = primeiro_valor(item.get("name"))
            if not nome:
                continue

            offers = item.get("offers", {})
            if isinstance(offers, list):
                offers = offers[0] if offers else {}
            if not isinstance(offers, dict):
                offers = {}

            aggregate = item.get("aggregateRating", {})
            if not isinstance(aggregate, dict):
                aggregate = {}

            marca = item.get("brand")
            if isinstance(marca, dict):
                marca = marca.get("name")

            url = primeiro_valor(item.get("url"), offers.get("url"))
            if url:
                url = urljoin(url_pagina, url)

            preco_atual = limpar_preco(primeiro_valor(
                offers.get("price"), offers.get("lowPrice")
            ))
            preco_original = limpar_preco(item.get("price"))
            if preco_original == preco_atual:
                preco_original = None

            desconto = None
            if preco_atual and preco_original and preco_original > preco_atual:
                desconto = round((1 - preco_atual / preco_original) * 100, 2)

            chave = url or nome
            if chave in vistos:
                continue
            vistos.add(chave)

            produtos.append({
                "nome_produto": nome,
                "categoria": primeiro_valor(item.get("category"), categoria_informada),
                "marca": marca,
                "preco_atual": preco_atual,
                "preco_original": preco_original,
                "desconto_percentual": desconto,
                "avaliacao": limpar_preco(aggregate.get("ratingValue")),
                "quantidade_avaliacoes": limpar_preco(aggregate.get("reviewCount")),
                "url_produto": url,
                "data_hora_coleta": datetime.now().astimezone().isoformat(timespec="seconds"),
            })

    return produtos


def texto_seletor(card, seletores):
    for seletor in seletores:
        elemento = card.select_one(seletor)
        if elemento:
            valor = elemento.get("content") or elemento.get("aria-label") or elemento.get_text(" ", strip=True)
            if valor:
                return valor
    return None


def extrair_cards_html(soup, url_pagina, categoria_informada):
    """
    Fallback genérico. Seletores podem precisar de ajuste conforme o HTML
    efetivamente entregue pelo site.
    """
    seletores_cards = [
        "[data-testid*='product']",
        "[data-product-id]",
        "article",
        ".productCard",
        ".product-card",
    ]
    cards = []
    for seletor in seletores_cards:
        encontrados = soup.select(seletor)
        if encontrados:
            cards = encontrados
            break

    produtos = []
    vistos = set()

    for card in cards:
        link = card.select_one("a[href]")
        nome = texto_seletor(card, [
            "[data-testid*='name']", "[class*='name']",
            "h2", "h3", "a[title]"
        ])
        if not nome and link:
            nome = link.get("title") or link.get_text(" ", strip=True)
        if not nome:
            continue

        href = link.get("href") if link else None
        url = urljoin(url_pagina, href) if href else None
        chave = url or nome
        if chave in vistos:
            continue
        vistos.add(chave)

        preco_atual = limpar_preco(texto_seletor(card, [
            "[data-testid*='price']", "[class*='price']",
            "[class*='Price']"
        ]))
        preco_original = limpar_preco(texto_seletor(card, [
            "[class*='old-price']", "[class*='original-price']",
            "del", "s"
        ]))
        desconto = None
        if preco_atual and preco_original and preco_original > preco_atual:
            desconto = round((1 - preco_atual / preco_original) * 100, 2)

        avaliacao = limpar_preco(texto_seletor(card, [
            "[data-testid*='rating']", "[class*='rating']",
            "[aria-label*='estrela']"
        ]))
        qtd_avaliacoes = limpar_preco(texto_seletor(card, [
            "[class*='review']", "[class*='evaluation']"
        ]))

        produtos.append({
            "nome_produto": nome,
            "categoria": categoria_informada,
            "marca": None,
            "preco_atual": preco_atual,
            "preco_original": preco_original,
            "desconto_percentual": desconto,
            "avaliacao": avaliacao,
            "quantidade_avaliacoes": qtd_avaliacoes,
            "url_produto": url,
            "data_hora_coleta": datetime.now().astimezone().isoformat(timespec="seconds"),
        })

    return produtos


def coletar_pagina(url, categoria=None, intervalo=3, html_local=None):
    if html_local:
        caminho = Path(html_local)
        html = caminho.read_text(encoding="utf-8")
        url_base = url or "https://www.kabum.com.br/"
    else:
        if not url:
            raise ValueError("Informe a URL da categoria com --url.")
        resposta = requests.get(
            url,
            headers={"User-Agent": USER_AGENT, "Accept-Language": "pt-BR,pt;q=0.9"},
            timeout=20,
        )
        resposta.raise_for_status()
        html = resposta.text
        url_base = resposta.url
        time.sleep(intervalo)  # pausa respeitosa entre acessos

    soup = BeautifulSoup(html, "html.parser")
    produtos = extrair_jsonld(soup, url_base, categoria)

    # Se não houver dados estruturados, tenta os cartões HTML.
    if not produtos:
        produtos = extrair_cards_html(soup, url_base, categoria)

    return produtos


def main():
    parser = argparse.ArgumentParser(
        description="Coleta didática de produtos de uma página de categoria."
    )
    parser.add_argument("--url", help="URL de uma página de categoria do KaBuM!")
    parser.add_argument("--categoria", default=None, help="Nome da categoria, por exemplo: notebooks")
    parser.add_argument("--intervalo", type=float, default=3.0, help="Pausa em segundos (padrão: 3)")
    parser.add_argument("--html-local", help="Arquivo HTML local para teste, sem acessar a internet")
    args = parser.parse_args()

    try:
        produtos = coletar_pagina(
            args.url, args.categoria, max(args.intervalo, 3.0), args.html_local
        )
    except requests.RequestException as erro:
        print(f"Erro na requisição: {erro}")
        return
    except (OSError, ValueError) as erro:
        print(f"Não foi possível iniciar a coleta: {erro}")
        return

    if not produtos:
        print(
            "Nenhum produto foi identificado. O site pode carregar os produtos "
            "via JavaScript ou ter alterado o HTML. Não tente contornar bloqueios; "
            "use o HTML local de demonstração ou uma fonte/API autorizada."
        )
        return

    df = pd.DataFrame(produtos, columns=COLUNAS)
    pasta_saida = Path("data")
    pasta_saida.mkdir(exist_ok=True)
    arquivo = pasta_saida / "produtos.csv"
    df.to_csv(arquivo, index=False, encoding="utf-8-sig")

    print(f"Coleta concluída: {len(df)} produto(s).")
    print(f"Arquivo salvo em: {arquivo.resolve()}")
    print(df.head())


if __name__ == "__main__":
    main()
