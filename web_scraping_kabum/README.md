# Web Scraping de Produtos – KaBuM!

Projeto didático em Python para praticar requisições HTTP, leitura de HTML,
extração de dados estruturados e organização com Pandas.

## Estrutura

```text
web_scraping_kabum/
├── main.py
├── requirements.txt
├── README.md
└── data/
    ├── produtos.csv
    └── demo_categoria.html
```

## 1. Preparar o ambiente

Abra o terminal dentro da pasta do projeto e, opcionalmente, crie um ambiente virtual:

```bash
python -m venv .venv
```

No Windows:

```bash
.venv\Scripts\activate
```

Instale as bibliotecas:

```bash
pip install -r requirements.txt
```

## 2. Executar a coleta

Copie a URL de uma página de categoria que possa ser acessada publicamente e execute:

```bash
python main.py --url "https://www.kabum.com.br/" --categoria "categoria escolhida"
```

O endereço acima é apenas um exemplo de formato. Substitua-o pela URL real
da categoria que deseja estudar. O script consulta uma página por execução
e aguarda pelo menos 3 segundos antes de encerrar a requisição.

## 3. Testar sem acessar o site

O HTML de demonstração permite verificar o funcionamento mesmo se o site
não entregar os produtos no HTML inicial:

```bash
python main.py --html-local data/demo_categoria.html --categoria "periféricos"
```

O resultado será gravado em `data/produtos.csv`.

## 4. O que o código faz

1. `requests.get()` solicita o HTML da página.
2. `BeautifulSoup` interpreta o HTML.
3. O script procura primeiro dados estruturados JSON-LD (`Product`).
4. Se não encontrar produtos em JSON-LD, tenta seletores HTML genéricos.
5. Cada produto é guardado em um dicionário dentro de uma lista.
6. `pandas.DataFrame()` transforma a lista em tabela.
7. `to_csv()` exporta os dados para CSV.

Os campos que não estiverem disponíveis ficam vazios (`None`/NaN). O desconto
é calculado somente quando há preço atual e preço original válidos.

## 5. Limitações importantes

- `requests` não executa JavaScript. Se a página montar os produtos somente
  depois do carregamento no navegador, os cartões podem não aparecer no HTML.
- Os seletores genéricos são uma tentativa inicial; o HTML real pode exigir
  ajustes após inspeção manual pelo DevTools do navegador.
- O script não contorna CAPTCHA, login, bloqueios, limites ou outros mecanismos
  de proteção.
- Antes de coletar dados, verifique os termos de uso, as políticas do site e
  as regras aplicáveis. Interrompa a coleta se houver bloqueio ou restrição.
- Para uso contínuo ou em escala, prefira uma API oficial/autorizada ou uma
  fonte de dados que permita expressamente essa utilização.

## 6. Ideias para análise com Pandas

Depois de gerar o CSV, você pode abrir outro notebook ou script e fazer:

```python
import pandas as pd

df = pd.read_csv("data/produtos.csv")

# Produtos mais caros
print(df.nlargest(5, "preco_atual")[["nome_produto", "preco_atual"]])

# Média de preços por categoria
print(df.groupby("categoria")["preco_atual"].mean())

# Marcas com mais produtos
print(df["marca"].value_counts())

# Maiores descontos
print(df.nlargest(5, "desconto_percentual")[
    ["nome_produto", "desconto_percentual"]
])
```

Essas análises dependem de os respectivos campos terem sido encontrados na coleta.
