# Projeto: Web Scraping de Produtos – KaBuM!

Desenvolva um script em Python para realizar Web Scraping de produtos do site KaBuM! (https://www.kabum.com.br/).

## Objetivo
Extrair informações de produtos disponíveis no site, estruturando os dados para posterior análise.

## 1. Informações que devem ser coletadas

Para cada produto encontrado, tente extrair:

- Nome do produto
- Categoria do produto
- Marca
- Preço atual
- Preço original (quando disponível)
- Percentual de desconto (quando disponível)
- Avaliação do produto (quando disponível)
- Quantidade de avaliações (quando disponível)
- URL do produto
- Data e hora da coleta

## 2. Tecnologias

Utilize as seguintes bibliotecas:

- requests: realizar requisições HTTP.
- BeautifulSoup: interpretar o HTML.
- pandas: organizar os dados.
- time: controlar intervalos entre requisições.
- datetime: registrar a data e hora da coleta.

## 3. Estrutura do projeto

Organize o código da seguinte maneira:

web_scraping_kabum/
│9
├── main.py
├── requirements.txt
│
├── data/
│   └── produtos.csv
│
└── README.md


## 4. Requisitos

1. Acessar uma página de categoria de produtos.
2. Identificar os elementos HTML que representam os produtos.
3. Extrair as informações disponíveis.
4. Armazenar os dados em uma lista de dicionários.
5. Converter os dados em um DataFrame utilizando Pandas.
6. Exportar os resultados para CSV.
7. Tratar possíveis erros durante a coleta.
8. Evitar requisições excessivas ao site.

## 5. Resultado esperado

Gerar um arquivo CSV estruturado, contendo os produtos encontrados.

O arquivo deverá permitir análises como:

- Produtos mais caros e mais baratos.
- Média de preços por categoria.
- Marcas com maior quantidade de produtos.
- Produtos com maiores descontos.
- Comparação de preços entre produtos.

## 6. Observações

- Não tente contornar CAPTCHA, bloqueios ou mecanismos de proteção.
- Respeite os termos de uso e as políticas de acesso do site.
- Se o site utilizar carregamento dinâmico via JavaScript, avalie alternativas como APIs públicas ou dados estruturados disponibilizados na página.
- Caso a estrutura do site impeça a extração, utilize uma página de demonstração com HTML local para fins didáticos.