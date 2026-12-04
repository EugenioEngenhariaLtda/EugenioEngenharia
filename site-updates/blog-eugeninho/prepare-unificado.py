"""Prepare the approved blog style update against the current production site.

This package updates the index, shared CSS, one existing guide, two new guides,
three cover images and the sitemap. It never builds or deploys the whole site.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import quote, urlsplit
import argparse
import hashlib
import html
import json
import re
import shutil
import struct

from lxml import etree
from lxml import html as lhtml

ROOT = Path(__file__).resolve().parent
ORIGIN = 'https://www.eugenioengenharia.com.br'
SITE = 'project-ca4db302-698e-45b6-837'
DATE = '2026-12-04'
GRID = 'mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-3'
BASELINES = {
    '/blog.html': '/blog',
    '/blog/eugeninho.css': '/blog/eugeninho.css',
    '/blog/licenciamento-ambiental.html': '/blog/licenciamento-ambiental',
    '/sitemap.xml': '/sitemap.xml',
}
OLD_ALIASES = {
    '/service/pgrs', '/service/precend', '/service/avcb', '/service/ctf',
    '/index#gestao', '/#gestao',
}


def esc(value):
    return html.escape(value, quote=True)


def fetch(path):
    with urlopen(ORIGIN + path, timeout=60) as response:
        assert response.status == 200, path
        return response.read()


def normalized_link(value):
    url = urlsplit(value)
    path = '/' + url.path.lstrip('/')
    if path.endswith('.html'):
        path = path[:-5]
    if path == '/index':
        path = '/'
    return (path.rstrip('/') or '/') + (('#' + url.fragment) if url.fragment else '')


def scene(article, cover=False):
    if article.get('cover_file'):
        source = ROOT / 'images' / article['cover_file']
        width, height = struct.unpack('>II', source.read_bytes()[16:24])
        image = f'<img src="/images/blog/eugeninho/{esc(article["cover_file"])}" width="{width}" height="{height}" alt="{esc(article["cover_alt"])}" loading="{"lazy" if cover else "eager"}" decoding="async">'
        return f'<figure class="{"eug-cover" if cover else "eug-single-hero"}">{image}</figure>'
    boxes = article.get('boxes', [[445,272,562,228],[445,523,562,226],[445,773,562,225],[445,1018,562,219],[445,1250,562,205]])
    index = 2 if article['slug'] == 'licenca-mesas-cadeiras-calcada-bh' else 0
    x, y, width, height = boxes[index]
    alt = 'Eugeninho com mesa e cadeiras em frente a um estabelecimento' if index == 2 else 'Eugeninho: ' + article['rows'][index][0].lower()
    return f'<figure class="eug-cover"><svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {width} {height}" preserveAspectRatio="xMidYMid slice" overflow="hidden" role="img" aria-label="{esc(alt)}"><image href="/images/blog/eugeninho/{article["slug"]}.png" width="1024" height="1536" /></svg></figure>'


def card(article):
    return f'<a href="/blog/{article["slug"]}" class="eug-card group overflow-hidden rounded-2xl border border-neutral-200 bg-white shadow-sm transition hover:-translate-y-1 hover:shadow-xl">{scene(article, True)}<div class="eug-card-copy"><p class="eug-card-series">EUGENINHO EXPLICA</p><h3 class="eug-card-title">{esc(article["title"])}</h3><p class="eug-card-description">{esc(article["description"])}</p><p class="eug-card-meta">Guia prático</p></div></a>'


def index(shell, articles):
    document = lhtml.document_fromstring(shell)
    grids = document.xpath('//main//div[@class="' + GRID + '"]')
    assert len(grids) == 1, 'The blog grid changed; inspect before publishing.'
    grid = grids[0]
    known = {'/blog/' + article['slug'] for article in articles} | OLD_ALIASES
    retained = [child for child in grid if child.tag != 'a' or normalized_link(child.get('href', '')) not in known]
    for child in list(grid):
        grid.remove(child)
    for article in articles:
        grid.append(lhtml.fromstring(card(article)))
    for child in retained:
        grid.append(child)
    # Keep any unrelated or newly published cards instead of silently dropping them.
    assert len(grid) == len(articles) + len(retained)
    return lhtml.tostring(document, encoding='utf-8', doctype='<!DOCTYPE html>')


def wrap(shell, main, article):
    before, tail = shell.split('<main', 1)
    after = tail.split('</main>', 1)[1]
    before = re.sub(r'<title>.*?</title>', '<title>' + esc(article['seo_title']) + '</title>', before, count=1, flags=re.S)
    before = re.sub(r'<meta name="description" content="[^"]*">', '<meta name="description" content="' + esc(article['description']) + '">', before, count=1)
    before = re.sub(r'<link\b(?=[^>]*\brel=[\"\x27]canonical[\"\x27])[^>]*>', '', before)
    if '<base ' not in before:
        before = before.replace('<head>', '<head><base href="/">', 1)
    canonical = ORIGIN + '/blog/' + article['slug']
    image = ORIGIN + '/images/blog/eugeninho/' + article['cover_file']
    schema = {
        '@context': 'https://schema.org', '@type': 'Article',
        'headline': article['title'], 'description': article['description'],
        'url': canonical, 'image': image, 'inLanguage': 'pt-BR',
        'dateModified': DATE,
        'author': {'@type': 'Organization', 'name': 'Eugênio Engenharia', 'url': ORIGIN},
        'publisher': {'@type': 'Organization', 'name': 'Eugênio Engenharia', 'url': ORIGIN},
    }
    metadata = f'<link rel="canonical" href="{canonical}"><meta property="og:type" content="article"><meta property="og:title" content="{esc(article["title"])}"><meta property="og:description" content="{esc(article["description"])}"><meta property="og:url" content="{canonical}"><meta property="og:image" content="{image}"><script type="application/ld+json">{json.dumps(schema,ensure_ascii=False).replace("<",chr(92)+"u003c")}</script>'
    return (before.replace('</head>', metadata + '</head>', 1) + main + after).encode('utf-8')


def article_page(shell, article, all_articles):
    by_slug = {entry['slug']: entry for entry in all_articles}
    pieces = [f'<main class="eug-article eug-compact"><nav class="eug-crumb" aria-label="Navegação do artigo"><a href="/blog">Blog</a> / Eugeninho explica</nav><p class="eug-series">{esc(article["category"])}</p><h1 class="eug-heading">{esc(article["title"])}</h1><div class="eug-rule"></div><p class="eug-intro">{esc(article["intro"])}</p><p class="eug-meta">Eugênio Engenharia · Atualizado em 4 de dezembro de 2026</p>', scene(article), f'<aside class="eug-says" aria-label="Eugeninho explica"><strong>Eugeninho explica</strong><p>{esc(article["explanation"])}</p></aside>']
    for index, (heading, text) in enumerate(article['rows'], 1):
        pieces.append(f'<section class="eug-text-step"><h2><span aria-hidden="true">{index}</span>{esc(heading)}</h2><p>{esc(text)}</p></section>')
    pieces.append('<section class="eug-faq"><h2>Perguntas frequentes</h2>')
    for heading, text in article['faq']:
        pieces.append(f'<h3>{esc(heading)}</h3><p>{esc(text)}</p>')
    whatsapp = 'https://wa.me/5531983320618?text=' + quote(article['wa'], safe='')
    pieces.append(f'</section><section class="eug-cta"><h2>Converse com a Eugênio Engenharia</h2><p>{esc(article["cta"])}</p><a class="eug-button" data-cta="blog-whatsapp" data-article="{article["slug"]}" href="{whatsapp}">Falar pelo WhatsApp</a></section><section class="eug-related"><h2>Leia também</h2><ul>')
    for slug in article['related']:
        pieces.append(f'<li><a href="/blog/{slug}">{esc(by_slug[slug]["title"])}</a></li>')
    pieces.append('</ul></section><section class="eug-sources"><h2>Fontes oficiais</h2><ul>')
    for label, source in article['sources']:
        pieces.append(f'<li><a href="{esc(source)}" rel="noopener noreferrer">{esc(label)}</a></li>')
    pieces.append('</ul></section><p class="eug-note">Conteúdo educativo. A avaliação deve considerar a atividade, a localização e as regras aplicáveis ao empreendimento. Ilustração educativa. Fontes consultadas em 04/12/2026.</p></main>')
    return wrap(shell, ''.join(pieces), article)


def validate(public, articles, additions, original_blog, original_sitemap):
    files = [entry for entry in public.rglob('*') if entry.is_file()]
    assert len(files) == 9, [str(entry) for entry in files]
    blog = lhtml.fromstring((public / 'blog.html').read_bytes())
    cards = blog.xpath('//main//a[contains(concat(" ",normalize-space(@class)," ")," eug-card ")]')
    expected = {'/blog/' + article['slug'] for article in articles}
    for href in expected:
        assert len([entry for entry in cards if entry.get('href') == href]) == 1, href
    assert not [entry for entry in blog.xpath('//main//a[.//h3]') if normalized_link(entry.get('href', '')) in OLD_ALIASES]
    table_cover = blog.xpath('//a[@href="/blog/licenca-mesas-cadeiras-calcada-bh"]//*[local-name()="svg"]')
    assert len(table_cover) == 1 and table_cover[0].get('viewbox', table_cover[0].get('viewBox')) == '445 773 562 225'
    assert table_cover[0].get('overflow') == 'hidden'
    for article in additions:
        document = lhtml.fromstring((public / 'blog' / (article['slug'] + '.html')).read_bytes())
        assert len(document.xpath('//h1')) == 1
        assert document.xpath('//h1')[0].text_content() == article['title']
        assert len(document.xpath('//figure[contains(@class,"eug-single-hero")]//img')) == 1
        assert len(document.xpath('//section[@class="eug-text-step"]')) == 5
        assert len(document.xpath('//link[@rel="canonical"]')) == 1
        assert document.xpath('//a[@data-cta="blog-whatsapp"]')[0].get('href').startswith('https://wa.me/5531983320618?text=')
        assert len(document.xpath('//link[@href="/blog/eugeninho.css"]')) == 1
        for heading, text in article['rows']:
            assert text in document.text_content(), heading
    old_urls = set(etree.fromstring(original_sitemap).xpath('//*[local-name()="loc"]/text()'))
    new_urls = etree.parse(str(public / 'sitemap.xml')).xpath('//*[local-name()="loc"]/text()')
    assert old_urls <= set(new_urls)
    assert len(new_urls) == len(set(new_urls))
    assert all(ORIGIN + href in new_urls for href in expected)
    old = lhtml.fromstring(original_blog)
    assert len(old.xpath('//main//a[.//h3]')) >= 10
    print('Validated: 10 standardized guides; table/chair cover; 3 concise guides with one illustration each; existing sitemap URLs retained.', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT / 'build-unificado')
    args = parser.parse_args()
    initial = json.loads((ROOT / 'articles.json').read_text())
    additions = json.loads((ROOT / 'articles-complementares.json').read_text())
    assert len(initial) == 7 and len(additions) == 3
    articles = initial + additions
    assert len({entry['slug'] for entry in articles}) == 10
    original = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for path, data in zip(BASELINES, pool.map(fetch, BASELINES.values())):
            original[path] = data
    snapshots = args.output / 'baselines'
    snapshots.mkdir(parents=True, exist_ok=True)
    for path, data in original.items():
        (snapshots / path.lstrip('/').replace('/', '__')).write_bytes(data)
    shell = original['/blog.html'].decode('utf-8')
    assert shell.count('<main') == shell.count('</main>') == 1
    public = args.output / 'public'
    if public.exists():
        shutil.rmtree(public)
    (public / 'blog').mkdir(parents=True)
    (public / 'images/blog/eugeninho').mkdir(parents=True)
    (public / 'blog.html').write_bytes(index(shell, articles))
    css = original['/blog/eugeninho.css'].decode('utf-8')
    css = re.sub(r'/\* BEGIN EUGENINHO BLOG UNIFICADO \*/.*?/\* END EUGENINHO BLOG UNIFICADO \*/\s*', '', css, flags=re.S)
    (public / 'blog/eugeninho.css').write_text(css.rstrip() + '\n' + (ROOT / 'styles-additions.css').read_text(), encoding='utf-8')
    for article in additions:
        (public / 'blog' / (article['slug'] + '.html')).write_bytes(article_page(shell, article, articles))
        shutil.copyfile(ROOT / 'images' / article['cover_file'], public / 'images/blog/eugeninho' / article['cover_file'])
    sitemap = etree.fromstring(original['/sitemap.xml'])
    namespace = 'http://www.sitemaps.org/schemas/sitemap/0.9'
    locations = set(sitemap.xpath('//*[local-name()="loc"]/text()'))
    for article in additions:
        url = ORIGIN + '/blog/' + article['slug']
        if url not in locations:
            node = etree.SubElement(sitemap, '{' + namespace + '}url')
            etree.SubElement(node, '{' + namespace + '}loc').text = url
            locations.add(url)
    (public / 'sitemap.xml').write_bytes(etree.tostring(sitemap, encoding='UTF-8', xml_declaration=True))
    validate(public, articles, additions, original['/blog.html'], original['/sitemap.xml'])
    paths = ['/' + str(entry.relative_to(public)) for entry in sorted(public.rglob('*')) if entry.is_file()]
    manifest = {
        'site_id': SITE, 'origin': ORIGIN, 'paths': paths,
        'replace_paths': list(BASELINES),
        'baseline_sha256': {path: hashlib.sha256(data).hexdigest() for path, data in original.items()},
        'baseline_urls': BASELINES,
        'article_urls': [ORIGIN + '/blog/' + entry['slug'] for entry in additions],
        'guide_count': 10,
    }
    (args.output / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Prepared update:', args.output, flush=True)


if __name__ == '__main__':
    main()
