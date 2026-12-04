> Revisão de 04/12/2026: para padronizar o blog e corrigir a capa de mesas e cadeiras, consulte [README-UNIFICADO.md](README-UNIFICADO.md). Os comandos abaixo registram a primeira publicação.

# Blog: Eugeninho explica

Sete artigos aprovados para preparação de publicação: engenho de publicidade,
mesas e cadeiras, toldo, PRECEND, AVCB/CLCB, PGRSS e Gestão da Regularidade.

Cada artigo apresenta cinco blocos de texto selecionável com a cena do Eugeninho
correspondente. O layout empilha os blocos no celular. As páginas incluem fontes
oficiais, leituras relacionadas e chamada específica para o WhatsApp comercial.

## Preparação

```sh
python -m pip install lxml==5.4.0
python site-updates/blog-eugeninho/prepare.py
```

O preparador obtém o cabeçalho, o rodapé e a página do blog publicados no momento
da execução. Os sete novos cards são acrescentados aos existentes. O sitemap
conserva os endereços anteriores e recebe as sete novas páginas.

## Publicação

O workflow `blog-eugeninho.yml` reutiliza o acesso Firebase já configurado no
repositório, `FIREBASE_SERVICE_ACCOUNT`. Se esse acesso não existir, o workflow
interrompe antes de criar qualquer versão do Hosting.

`deploy.py` lê a versão atual do site `project-ca4db302-698e-45b6-837` e preserva
sua configuração e os hashes de todos os arquivos existentes. As únicas
substituições previstas são `/blog.html` e `/sitemap.xml`. Os demais arquivos
do pacote são novos. Home, sistema interno, Área do Cliente, Firestore,
Authentication e Functions não são modificados.

Antes da liberação, o script confere o manifesto completo e se a versão pública
permaneceu a mesma durante a preparação. Qualquer divergência interrompe o
processo sem publicar. A versão anterior fica registrada em `deployment-plan.json`
e continua disponível no histórico do Hosting.

As imagens são as artes revisadas por José. Os recortes são feitos somente na
apresentação HTML/SVG, preservando os arquivos originais.
