"""Build the seven illustrated posts against the current public blog shell."""
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import quote
import json, re, html, shutil, math, argparse
from lxml import etree
from lxml import html as lhtml

ROOT=Path(__file__).resolve().parent
ORIGIN='https://www.eugenioengenharia.com.br'
DATA=ROOT/'articles.json'

CSS='''
.eug-article{padding:112px 24px 64px;max-width:1200px;margin:auto;color:#172027}
.eug-crumb{font-size:15px;color:#565e62;margin-bottom:22px}.eug-crumb a{text-decoration:underline}
.eug-series{font-size:14px;font-weight:800;letter-spacing:.06em;text-transform:uppercase}
.eug-heading{font-size:clamp(30px,3.4vw,44px);line-height:1.15;font-weight:900;max-width:950px;margin:12px 0 20px}
.eug-rule{width:90px;height:5px;background:#ffd900;margin:20px 0}.eug-intro{max-width:900px;font-size:18px;line-height:1.7}
.eug-meta{color:#62686c;font-size:14px;margin:14px 0 28px}
.eug-row{display:grid;grid-template-columns:1fr 1.15fr;align-items:center;gap:36px;border-top:1px solid #d9dde0;padding:32px 0}
.eug-row h2{font-size:25px;font-weight:800;line-height:1.25;margin:0 0 15px}.eug-row h2 span{display:inline-flex;width:38px;height:38px;align-items:center;justify-content:center;background:#ffdc00;border-radius:50%;margin-right:10px;font-size:23px}
.eug-row p,.eug-faq p{font-size:18px;line-height:1.75;margin:0}.eug-scene{overflow:hidden;border-radius:16px;margin:0;background:#f6f6f4}.eug-scene svg{display:block;width:100%;height:auto}
.eug-faq{max-width:900px;border-top:1px solid #d9dde0;margin-top:12px;padding-top:32px}.eug-faq h2,.eug-sources h2,.eug-related h2{font-size:26px;font-weight:800;margin-bottom:18px}.eug-faq h3{font-size:20px;font-weight:800;margin:22px 0 10px}
.eug-cta{background:#152026;color:#fff;border-left:7px solid #ffdc00;border-radius:12px;padding:28px;margin:36px 0}.eug-cta h2{font-size:26px;line-height:1.25;font-weight:800;margin-bottom:12px}.eug-cta p{font-size:17px;line-height:1.6;margin-bottom:20px}.eug-button{display:inline-block;padding:13px 20px;border-radius:8px;background:#ffdc00;color:#152026;font-weight:800;font-size:17px;text-decoration:none}.eug-button:focus-visible{outline:3px solid #fff;outline-offset:4px}
.eug-sources,.eug-related{font-size:16px;line-height:1.6;margin:32px 0}.eug-sources ul,.eug-related ul{list-style:disc;padding-left:24px}.eug-sources a,.eug-related a,.eug-intro a{color:#365d66;text-decoration:underline;overflow-wrap:anywhere}.eug-note{font-size:14px;line-height:1.6;color:#62686c}
.eug-cover{height:160px;overflow:hidden;background:#f5f5f3}.eug-cover svg{height:100%;width:100%;display:block}.eug-card:focus-visible{outline:3px solid #a07800;outline-offset:3px}
@media(max-width:720px){.eug-article{padding:108px 20px 40px}.eug-row{grid-template-columns:1fr;gap:18px;padding:26px 0}.eug-heading{font-size:32px}.eug-row h2{font-size:23px}.eug-row p,.eug-faq p{font-size:18px}.eug-cta{padding:22px}.eug-scene{width:100%}}
'''

def esc(s):return html.escape(s,quote=True)
def md_inline(s):
    result=[];pos=0
    for m in re.finditer(r'\[([^\]]+)\]\((https?://[^\s]+)\)',s):
        result.extend([esc(s[pos:m.start()]),f'<a href="{esc(m[2])}" rel="noopener noreferrer">{esc(m[1])}</a>']);pos=m.end()
    result.append(esc(s[pos:]));return ''.join(result)

def scene(a,i,cover=False):
    boxes=a.get('boxes',[[445,272,562,228],[445,523,562,226],[445,773,562,225],[445,1018,562,219],[445,1250,562,205]])
    x,y,w,h=boxes[i]
    alt=f"Eugeninho: {a['rows'][i][0].lower()}"
    return f'<figure class="{"eug-cover" if cover else "eug-scene"}"><svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {h}" role="img" aria-label="{esc(alt)}"><image href="/images/blog/eugeninho/{a["slug"]}.png" width="1024" height="1536" /></svg></figure>'

def head_extra(a,url):
    schema={'@context':'https://schema.org','@type':'Article','headline':a['title'],'description':a['description'],'url':url,'inLanguage':'pt-BR','dateModified':'2026-12-04','author':{'@type':'Organization','name':'Eugênio Engenharia','url':ORIGIN},'publisher':{'@type':'Organization','name':'Eugênio Engenharia','url':ORIGIN}}
    return f'<link rel="canonical" href="{url}"><meta property="og:title" content="{esc(a["title"])}"><meta property="og:description" content="{esc(a["description"])}"><meta property="og:type" content="article"><meta property="og:url" content="{url}"><meta property="og:image" content="{ORIGIN}/images/blog/eugeninho/{a["slug"]}.png"><script type="application/ld+json">{json.dumps(schema,ensure_ascii=False).replace("<",chr(92)+"u003c")}</script>'

def source_shell():
    with urlopen(ORIGIN+'/blog',timeout=40) as r:s=r.read().decode('utf-8')
    assert '<title>Blog | Eugênio Engenharia</title>' in s
    assert len(re.findall(r'<main\b',s))==1 and len(re.findall(r'</main>',s))==1
    assert 'Header.' in s and 'Todos os artigos' in s
    return s

def wrap(shell,main,a):
    before,tail=shell.split('<main',1)
    after=tail.split('</main>',1)[1]
    before=re.sub(r'<title>.*?</title>',f'<title>{esc(a["seo_title"])}</title>',before,count=1)
    before=re.sub(r'<meta name="description" content="[^"]*">',f'<meta name="description" content="{esc(a["description"])}">',before,count=1)
    before=before.replace('<head>','<head><base href="/">',1)
    before=before.replace('</head>',f'<link rel="stylesheet" href="/blog/eugeninho.css">{head_extra(a,ORIGIN+"/blog/"+a["slug"])}</head>',1)
    return before+main+after

def article(shell,a,by_slug):
    intro=md_inline(a['intro'])
    chunks=[f'<main class="eug-article"><nav class="eug-crumb" aria-label="Navegação do artigo"><a href="/blog">Blog</a> / Eugeninho explica</nav><p class="eug-series">{esc(a["category"])}</p><h1 class="eug-heading">{esc(a["title"])}</h1><div class="eug-rule"></div><p class="eug-intro">{intro}</p><p class="eug-meta">Eugênio Engenharia · Atualizado em 4 de dezembro de 2026</p>']
    for i,(h,p) in enumerate(a['rows']):
        chunks.append(f'<section class="eug-row"><div><h2><span aria-hidden="true">{i+1}</span>{esc(h)}</h2><p>{esc(p)}</p></div>{scene(a,i)}</section>')
    chunks.append('<section class="eug-faq"><h2>Perguntas frequentes</h2>')
    for h,p in a['faq']:chunks.append(f'<h3>{esc(h)}</h3><p>{md_inline(p)}</p>')
    chunks.append('</section>')
    wa='https://wa.me/5531983320618?text='+quote(a['wa'],safe='')
    chunks.append(f'<section class="eug-cta"><h2>Converse com a Eugênio Engenharia</h2><p>{esc(a["cta"])}</p><a class="eug-button" href="{wa}" data-cta="blog-whatsapp" data-article="{a["slug"]}">Falar pelo WhatsApp</a></section>')
    chunks.append('<section class="eug-related"><h2>Leia também</h2><ul>')
    for slug in a['related']:chunks.append(f'<li><a href="/blog/{slug}">{esc(by_slug[slug]["title"])}</a></li>')
    chunks.append('</ul></section><section class="eug-sources"><h2>Fontes oficiais</h2><ul>')
    for label,url in a['sources']:chunks.append(f'<li><a href="{esc(url)}" rel="noopener noreferrer">{esc(label)}</a></li>')
    chunks.append('</ul></section><p class="eug-note">Ilustrações educativas. O enquadramento deve considerar a atividade, a localização e as exigências aplicáveis ao empreendimento. Fontes conferidas em 04/12/2026.</p></main>')
    return wrap(shell,''.join(chunks),a)

def index(shell,items):
    cards=[]
    for a in items:
        cards.append(f'<a href="/blog/{a["slug"]}" class="eug-card group overflow-hidden rounded-2xl border border-neutral-200 bg-white shadow-sm transition hover:-translate-y-1 hover:shadow-xl">{scene(a,0,True)}<div class="p-4"><p class="text-xs font-black text-neutral-600">EUGENINHO EXPLICA</p><h3 class="mt-2 text-lg font-black leading-6">{esc(a["title"])}</h3><p class="mt-3 text-sm leading-6 text-neutral-600">{esc(a["description"])}</p><p class="mt-4 text-xs text-neutral-500">Guia ilustrado</p></div></a>')
    marker='<div class="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-3">'
    assert shell.count(marker)==1,'Blog grid changed; inspect before publishing.'
    out=shell.replace(marker,marker+''.join(cards),1)
    out=out.replace('<head>','<head><base href="/">',1)
    out=out.replace('</head>','<link rel="canonical" href="'+ORIGIN+'/blog"><link rel="stylesheet" href="/blog/eugeninho.css"></head>',1)
    return out

def validate(public,items):
    files=list(public.rglob('*'));files=[f for f in files if f.is_file()]
    assert len(files)==17,(len(files),files)
    blog=lhtml.fromstring((public/'blog.html').read_bytes())
    for a in items:
        path=public/'blog'/(a['slug']+'.html');doc=lhtml.fromstring(path.read_bytes())
        assert len(doc.xpath('//h1'))==1
        assert doc.xpath('//h1')[0].text_content()==a['title']
        assert len(doc.xpath('//section[@class="eug-row"]'))==5
        assert len(doc.xpath('//figure[@class="eug-scene"]'))==5
        assert doc.xpath('//a[@data-cta="blog-whatsapp"]')[0].get('href').startswith('https://wa.me/5531983320618?text=')
        assert len(doc.xpath('//link[@rel="canonical"]'))==1
        assert blog.xpath('//a[@href="/blog/'+a['slug']+'"]')
        for h,p in a['rows']:assert p in doc.text_content(),(a['slug'],h)
        for link in doc.xpath('//a[starts-with(@href,"/blog/")]'):
            target=link.get('href').rstrip('/').split('/')[-1]
            assert (public/'blog'/(target+'.html')).exists(),target
        assert (public/'images/blog/eugeninho'/(a['slug']+'.png')).is_file()
    assert 'grid-template-columns:1fr' in CSS and 'font-size:18px' in CSS
    sitemap=etree.parse(str(public/'sitemap.xml'))
    locations=sitemap.xpath('//*[local-name()="loc"]/text()')
    for a in items:assert ORIGIN+'/blog/'+a['slug'] in locations
    print('Validated: 7 articles, 35 text/scene blocks, 7 WhatsApp links, 7 index cards and related links.')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=ROOT/'build');ap.add_argument('--shell',type=Path);args=ap.parse_args()
    data=json.loads(DATA.read_text());assert len(data)==7
    shell=args.shell.read_text() if args.shell else source_shell()
    out=args.output;public=out/'public';(public/'blog').mkdir(parents=True,exist_ok=True);(public/'images/blog/eugeninho').mkdir(parents=True,exist_ok=True)
    by_slug={a['slug']:a for a in data}
    for a in data:
        (public/'blog'/(a['slug']+'.html')).write_text(article(shell,a,by_slug),encoding='utf-8')
        shutil.copyfile(ROOT/'images'/(a['slug']+'.png'),public/'images/blog/eugeninho'/(a['slug']+'.png'))
    (public/'blog/eugeninho.css').write_text(CSS,encoding='utf-8')
    (public/'blog.html').write_text(index(shell,data),encoding='utf-8')
    (out/'blog-original.html').write_text(shell,encoding='utf-8')
    with urlopen(ORIGIN+'/sitemap.xml',timeout=40) as r:old_sitemap=r.read()
    (out/'sitemap-original.xml').write_bytes(old_sitemap)
    sitemap=etree.fromstring(old_sitemap);ns='http://www.sitemaps.org/schemas/sitemap/0.9'
    locations=set(sitemap.xpath('//*[local-name()="loc"]/text()'))
    for a in data:
        url=ORIGIN+'/blog/'+a['slug']
        if url not in locations:
            node=etree.SubElement(sitemap,'{'+ns+'}url');etree.SubElement(node,'{'+ns+'}loc').text=url
    (public/'sitemap.xml').write_bytes(etree.tostring(sitemap,encoding='UTF-8',xml_declaration=True))
    validate(public,data)
    manifest={'site_id':'project-ca4db302-698e-45b6-837','origin':ORIGIN,'paths':['/'+str(p.relative_to(public)) for p in sorted(public.rglob('*')) if p.is_file()],'article_urls':[ORIGIN+'/blog/'+a['slug'] for a in data]}
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    print('Build output:',out)

if __name__=='__main__':main()
