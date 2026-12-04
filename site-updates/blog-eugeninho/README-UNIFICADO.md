# Revisão do blog — Eugeninho explica

Pedido de José em 04/12/2026: mostrar mesa e cadeiras na capa correspondente e
padronizar os cartões antigos no formato didático do Eugeninho, com poucas imagens.

## Resultado preparado

- O índice reúne dez guias da mesma série.
- A capa de mesas e cadeiras usa a terceira cena da arte aprovada, com o mobiliário visível.
- Licenciamento ambiental, PGRS e CTF/IBAMA recebem uma ilustração de abertura e cinco passos curtos em texto.
- Os cartões antigos de PRECEND, AVCB/CLCB e Gestão Ambiental são reunidos aos guias já publicados desses assuntos.
- O endereço existente `/blog/licenciamento-ambiental` é preservado.
- As páginas comerciais `/service/pgrs`, `/service/precend`, `/service/avcb` e `/service/ctf`, a home e os sete guias anteriores continuam disponíveis.

## Preparação e validação

Use Python com `lxml==5.4.0` e execute:

```sh
python site-updates/blog-eugeninho/prepare-unificado.py
```

A saída fica em `build-unificado/`, que não é versionado. O preparador consulta
o índice, o CSS, o artigo existente de licenciamento e o sitemap atuais; gera os
nove arquivos da alteração e guarda os hashes das quatro substituições previstas.
O índice remove somente as entradas reconhecidas do lote e conserva cartões
desconhecidos que tenham sido acrescentados por outro trabalho. Novas execuções
da preparação não duplicam os dez guias.

## Publicação

Com acesso existente ao projeto institucional `project-ca4db302-698e-45b6-837`:

```sh
FIREBASE_ACCESS_TOKEN="$(gcloud auth print-access-token)" python site-updates/blog-eugeninho/deploy-unificado.py
FIREBASE_ACCESS_TOKEN="$(gcloud auth print-access-token)" python site-updates/blog-eugeninho/deploy-unificado.py --publish
```

O primeiro comando realiza somente a verificação prévia. O segundo publica o
pacote revisado. O token permanece no ambiente do processo e não deve ser
copiado para a conversa, arquivos de projeto ou repositório.

O publicador mantém a configuração da versão atual do Firebase Hosting e todos
os arquivos fora da lista explícita. As substituições permitidas são somente:

1. `/blog.html`;
2. `/blog/eugeninho.css`;
3. `/blog/licenciamento-ambiental.html`;
4. `/sitemap.xml`.

Os outros cinco arquivos são duas páginas novas e três capas PNG. Se um destino
novo já existir com conteúdo diferente, a operação interrompe. Se o pacote
inteiro já estiver publicado, não cria outra versão. Também interrompe antes
da liberação se o conteúdo de origem ou a versão pública mudar durante o processo.
A versão anterior fica no histórico do Hosting e em `deployment-plan.json`.

Não executar os scripts antigos `prepare.py` e `deploy.py` para esta revisão;
eles descrevem a primeira publicação dos sete artigos e têm outra lista de arquivos.
Não executar um deploy integral da branch main para aplicar esta alteração.

## Conferência após publicar

- Índice com os dez guias conhecidos e sem os seis cartões antigos duplicados.
- Mesa e cadeiras visíveis na capa; sem faixa de outro quadro na miniatura.
- Novos guias e capas respondendo HTTP 200.
- Um título principal, uma ilustração de abertura e cinco passos nos três guias revisados.
- Links de WhatsApp, canônicas, fontes e leituras relacionadas coerentes.
- Sitemap conservando todos os endereços anteriores e incluindo os dois novos.
- Conferência visual no computador e no celular quando houver ambiente de navegador disponível.

## Fontes e arte

As fontes oficiais estão no próprio `articles-complementares.json` e nas páginas
geradas. Foram consultadas em 04/12/2026: PBH, Câmara dos Deputados/Lei 12.305/2010,
MMA e Ibama. O conteúdo evita afirmar exigência universal ou prometer deferimento.

As três capas foram geradas com a referência aprovada do Eugeninho: pele morena,
olhos castanhos grandes, cabelo preto curto, cavanhaque, capacete amarelo, terno
cinza-escuro e gravata preta. Usam cena única horizontal, sem texto nem marcas de
órgãos públicos. Arquivos: `licenciamento-ambiental-capa.png`, `pgrs-capa.png` e
`ctf-ibama-capa.png`, todos em `images/`. A imagem original aprovada de mesas e
cadeiras foi preservada; a alteração de capa ocorre no recorte SVG do índice.
