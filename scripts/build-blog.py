"""Build the three static blog editions from blog-posts.json and existing site chrome."""
from datetime import date
from pathlib import Path
from site_content import link_service_names
from clinic_guide import article as clinic_article, L as CLINIC_LABELS
from html import escape
import json
import re
import math
import argparse
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
CONTENT = json.loads((ROOT / 'scripts/blog-posts.json').read_text())
DATA = CONTENT['site']
POSTS = CONTENT['posts']
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--slug', help='Regenerate only this Polish article slug plus all blog listings')
parser.add_argument('--article-only', action='store_true', help='Regenerate article pages without blog listings or sitemap')
args = parser.parse_args()
if args.slug and not any(post['pl']['slug'] == args.slug for post in POSTS):
    parser.error('Unknown Polish article slug')
DOMAIN = 'https://ltsmarket.pl'
PAGE_SIZE = 4
PAGE_COUNT = max(1, math.ceil(len(POSTS) / PAGE_SIZE))
LABELS = {
    'pl': {'minutes': 'około {n} min czytania', 'pages': 'Strony bloga', 'page': 'Strona'},
    'en': {'minutes': 'about {n} min read', 'pages': 'Blog pages', 'page': 'Page'},
    'ru': {'minutes': 'около {n} мин чтения', 'pages': 'Страницы блога', 'page': 'Страница'},
}
AUTHORS = {
    'oleksandr': {
        'pl': ('Oleksandr Padalko', 'Specjalista ds. cyfrowego rozwoju biznesu, widoczności w wyszukiwarkach i promocji w systemach AI.'),
        'ru': ('Александр Падалко', 'Специалист по цифровому развитию бизнеса, поисковой видимости и продвижению в AI-системах.'),
        'en': ('Oleksandr Padalko', 'Specialist in digital business development, search visibility and AI search optimization.'),
    },
    'dmytro': {
        'pl': ('Dmytro Zaitsev', 'CEO, założyciel i główny specjalista techniczny'),
        'ru': ('Dmytro Zaitsev', 'CEO, основатель и главный технический специалист'),
        'en': ('Dmytro Zaitsev', 'CEO, founder and lead technical specialist'),
    },
    'sofiia': {
        'pl': ('Sofiia Shcherbakova', 'Menedżer ds. obsługi klienta'),
        'ru': ('Sofiia Shcherbakova', 'менеджер по работе с клиентами'),
        'en': ('Sofiia Shcherbakova', 'Client Manager'),
    },
}
AUTHOR_IDS = {
    'oleksandr': 'https://ltsmarket.pl/#author-oleksandr-padalko',
    'dmytro': 'https://ltsmarket.pl/#author-dmytro-zaitsev',
    'sofiia': 'https://ltsmarket.pl/#author-sofiia-shcherbakova',
}

def listing_route(lang, page=1):
    return prefix(lang) + 'blog/' + (f'page/{page}/' if page > 1 else '')

def page_posts(page):
    return list(reversed(list(enumerate(POSTS, 1))))[(page - 1) * PAGE_SIZE:page * PAGE_SIZE]


def author_name(entry, lang):
    if entry.get('author_key'):
        return AUTHORS[entry['author_key']][lang][0]
    return entry.get('author_display', entry.get('author', ''))


def reading_text(entry):
    rendered = entry.get('sections_html')
    if isinstance(rendered, list):
        sections = ' '.join(text for _, text in rendered)
    else:
        sections = ' '.join(h + ' ' + text for h, text in entry['sections'])
    return entry['lead'] + ' ' + entry.get('intro_html', '') + ' ' + sections


def prefix(lang):
    return '/' if lang == 'pl' else f'/{lang}/'

def route(lang, article=False):
    return prefix(lang) + 'blog/' + (POSTS[article - 1][lang]['slug'] + '/' if article else '')

def image_tag(entry):
    if not entry.get('image'):
        return ''
    css = 'blog-article__image'
    loading = 'fetchpriority="high"'
    image = f'<img class="{css}" src="{escape(entry["image"], quote=True)}" alt="{escape(entry["image_alt"], quote=True)}" width="{entry["image_width"]}" height="{entry["image_height"]}" {loading} decoding="async">'
    return f'<figure>{image}<figcaption class="blog-card__date">{escape(entry["image_caption"])}</figcaption></figure>' if entry.get('image_caption') else image

def build(lang, article, page=1):
    d = {**DATA[lang], **(POSTS[article - 1][lang] if article else {})}
    if article and d.get('author_key'):
        d['author'], d['author_title'] = AUTHORS[d['author_key']][lang]
        d.update(author_type='Person', author_schema_name=d['author'],
                 author_meta=d['author'], author_display=d['author'])
        d.pop('author_url', None)
    source = (ROOT / (prefix(lang).strip('/') + '/leasing.html').lstrip('/')).read_text()
    head, rest = source.split('  <body>', 1)
    main_match = re.search(r'<main\b[^>]*\bid="main-content"[^>]*>.*?</main>', rest, flags=re.S)
    if not main_match:
        raise ValueError(f'Main element missing in {lang} Leasing template')
    before, after = rest[:main_match.start()], rest[main_match.end():]
    title = d['seo'] if article else d['blog'] + ' | ' + {'pl':'Poradniki dla gabinetów','en':'Guides for salon owners','ru':'Статьи для владельцев кабинетов'}[lang]
    if not article and page > 1:
        title += f' | {LABELS[lang]["page"]} {page}'
    desc = d['description'] if article else d['intro']
    head = re.sub(r'<title>.*?</title>', '<title>'+escape(title)+'</title>', head)
    for key in ['description', 'og:description', 'twitter:description']:
        head = re.sub(r'((?:name|property)="'+key+r'" content=")[^"]*', lambda m:m[1]+escape(desc,quote=True), head)
    for key in ['og:title', 'twitter:title']:
        head = re.sub(r'(property="'+key+r'" content="|name="'+key+r'" content=")[^"]*',lambda m:m[1]+escape(title,quote=True),head)
    for other in DATA:
        head = head.replace(DOMAIN+prefix(other)+'leasing.html',DOMAIN+route(other,article))
    if not article:
        for other in DATA:
            head = head.replace(DOMAIN+route(other), DOMAIN+listing_route(other,page))
    head = head.replace('/css/leasing.css','/css/blog.css')
    if article and d.get('clinic_guide'):
        head = head.replace('</head>', '<link rel="stylesheet" href="/css/clinic-guide.css">\n</head>')
    if article:
        head = head.replace('property="og:type" content="website"','property="og:type" content="article"')
    social_image = d.get('image') or d.get('social_image') if article else None
    if article and d.get('gallery_html'):
        head = head.replace('</head>', '<link rel="stylesheet" href="/css/lumos.css">\n</head>', 1)
    if article and d.get('no_social_image'):
        head = re.sub(r'^\s*<meta\s+[^>]*(?:property|name)="(?:og:image(?::[^\"]*)?|twitter:image(?::[^\"]*)?)"[^>]*>\s*', '\n', head, flags=re.M)
    if article and d.get('no_social_image'):
        head = re.sub(r'(name="twitter:card" content=")[^"]*', r'\1summary', head)
    if article and d.get('context_links_only'):
        head = head.replace('</head>', '<style>.blog-article .alpha-faq details{border-bottom:1px solid var(--color-border);padding:16px 0}.blog-article .alpha-faq summary{cursor:pointer;font-weight:600}.blog-article .alpha-faq p{margin-top:12px}</style></head>')
    if social_image:
        replacements = {'og:image': DOMAIN+social_image, 'twitter:image': DOMAIN+social_image,
                        'og:image:alt': d.get('image_alt', d['title']), 'twitter:image:alt': d.get('image_alt', d['title']),
                        'og:image:width': str(d.get('image_width', 1200)), 'og:image:height': str(d.get('image_height', 720))}
        for key, value in replacements.items():
            head = re.sub(r'((?:name|property)="'+re.escape(key)+r'" content=")[^"]*', lambda m: m[1]+escape(value, quote=True), head)
    crumbs = [{'@type':'ListItem','position':1,'name':d['home'],'item':{'@id':DOMAIN+prefix(lang)}}, {'@type':'ListItem','position':2,'name':d['blog'],'item':{'@id':DOMAIN+route(lang)}}]
    if article:
        crumbs.append({'@type':'ListItem','position':3,'name':d['title'],'item':{'@id':DOMAIN+route(lang,article)}})
    schema = {'@context':'https://schema.org','@type':'BlogPosting' if article else 'Blog','@id':DOMAIN+route(lang,article)+'#'+('article' if article else 'blog'),'url':DOMAIN+route(lang,article),'name':d['title'] if article else d['blog'],'description':desc,'inLanguage':lang,'publisher':{'@type':'Organization','@id':DOMAIN+'/#organization','name':'LTS Market','url':DOMAIN+'/'}}
    if article:
        if d.get('author_meta'):
            head = head.replace('</head>', '<meta name="author" content="'+escape(d['author_meta'], quote=True)+'">\n</head>', 1)
        schema.update(headline=d['title'],mainEntityOfPage=DOMAIN+route(lang,article))
        for key in ('articleSection', 'keywords', 'about', 'mentions', 'citation', 'hasPart'):
            if d.get(key): schema[key] = d[key]
        if not d.get('no_social_image'): schema['image']=DOMAIN+(social_image or '/assets/img/hero-lts-market.jpg')
        if d.get('modified'): schema['dateModified']=d['modified']
        if d.get('date'): schema['datePublished']=d['date']
        if d.get('author'):
            schema['author']={'@type':d.get('author_type', 'Person' if d.get('author_key') else 'Organization'),'name':d.get('author_schema_name', d['author'])}
            if d.get('author_key'): schema['author']['@id']=AUTHOR_IDS[d['author_key']]
            if d.get('author_title'): schema['author']['jobTitle']=d['author_title']
            if d.get('author_url'): schema['author']['url']=d['author_url']
    else:
        schema['blogPost']=[{'@type':'BlogPosting','headline':post[lang]['title'],'url':DOMAIN+route(lang,i)} for i,post in page_posts(page)]
        schema.update({'@id': DOMAIN+listing_route(lang,page)+'#blog', 'url': DOMAIN+listing_route(lang,page)})
    schemas=[schema,{'@context':'https://schema.org','@type':'BreadcrumbList','itemListElement':crumbs}]
    faq_pairs = d.get('faq_schema', [])
    if article and d.get('clinic_guide'):
        _,_,_,faq_pairs=clinic_article(lang)
    if faq_pairs:
        schemas.append({'@context':'https://schema.org','@type':'FAQPage','mainEntity':[{'@type':'Question','name':q,'acceptedAnswer':{'@type':'Answer','text':a}} for q,a in faq_pairs]})
    structured = '\n'.join('<script type="application/ld+json">'+json.dumps(s,ensure_ascii=False)+'</script>' for s in schemas)
    head = re.sub(r'<script type="application/ld\+json">.*?</script>',lambda m:structured,head,flags=re.S)
    # Only language links change to the equivalent blog page; commercial links stay intact.
    def languages(m):
        tag=m[0]
        for other in DATA:
            tag=tag.replace('href="'+prefix(other)+'leasing.html"','href="'+(route(other,article) if article else listing_route(other,page))+'"')
        return tag
    before=re.sub(r'<a\b[^>]*\blang="[^"]+"[^>]*>',languages,before)
    after=re.sub(r'<a\b[^>]*\blang="[^"]+"[^>]*>',languages,after)
    before=before.replace('class="desktop-nav__link is-active" href="'+prefix(lang)+'leasing.html" aria-current="page"','class="desktop-nav__link" href="'+prefix(lang)+'leasing.html"')
    before=before.replace('class="desktop-nav__link" href="'+route(lang)+'"','class="desktop-nav__link is-active" href="'+route(lang)+'"'+(' aria-current="page"' if not article else ''))
    breadcrumb=f'<nav class="blog-breadcrumb" aria-label="{escape(d["home"])}"><a href="{prefix(lang)}">{d["home"]}</a><span aria-hidden="true"> / </span>'
    breadcrumb += f'<a href="{route(lang)}">{d["blog"]}</a>' if article else f'<span aria-current="page">{d["blog"]}</span>'
    breadcrumb+='</nav>'
    if article:
        if d.get('clinic_guide'):
            guide_lead,guide_intro,guide_sections,_=clinic_article(lang)
            d['lead']=guide_lead
            d['intro_html']=guide_intro
            d['sections']=guide_sections
            d['sections_html']=guide_sections
        toc='<nav class="blog-toc" aria-label="'+d['toc']+'"><h2>'+d['toc']+'</h2><ol>'+''.join(f'<li><a href="#section-{i}">{escape(h)}</a></li>' for i,(h,p) in enumerate(d['sections'],1))+'</ol></nav>'
        sections=''.join(f'<section aria-labelledby="section-{i}"><h2 id="section-{i}">{escape(h)}</h2>'+''.join('<p>'+p.format(prefix=prefix(lang))+'</p>' for p in text.split('\n'))+'</section>' for i,(h,text) in enumerate(d['sections'],1))
        if isinstance(d.get('sections_html'), list):
            rendered_sections=d['sections_html']
            if len(rendered_sections) != len(d['sections']):
                raise ValueError(f'Section count mismatch in {lang}: {d["title"]}')
            for index, ((source_title, _), (rendered_title, body)) in enumerate(zip(d['sections'], rendered_sections), 1):
                if source_title != rendered_title or not re.sub(r'<[^>]+>', '', body).strip():
                    raise ValueError(f'Empty or mismatched section {index} in {lang}: {d["title"]}')
            sections=''.join(f'<section aria-labelledby="section-{i}"><h2 id="section-{i}">{escape(title)}</h2>{body}</section>' for i,(title,body) in enumerate(rendered_sections,1))
        elif d.get('sections_html'):
            sections=''.join(f'<section aria-labelledby="section-{i}"><h2 id="section-{i}">{escape(h)}</h2>{text}</section>' for i,(h,text) in enumerate(d['sections'],1))
        if d.get('partner_html'):
            sections += d['partner_html']
        cta='' if d.get("hide_cta") or d.get("single_cta") or d.get("clinic_guide") or d.get("standard_cta") else f'<aside class="blog-cta"><h2>{d["cta"]}</h2><a class="button button--primary" href="{prefix(lang)}kontakt.html">{d["contact"]}</a></aside>'
        if d.get('standard_cta'):
            action=d['standard_cta']
            include = ' data-ai-include="true"' if action.get('include_links_in_markdown') else ''
            buttons=''.join(f'<a class="button {"button--primary" if n==0 else "button--outline"}"{include} href="{escape(item["url"],quote=True)}">{escape(item["label"])}</a>' for n,item in enumerate(action['buttons']))
            price = f'<p>{escape(action["price"])}</p>' if action.get('price') else ''
            cta=f'<aside class="blog-cta"><h2>{escape(action["title"])}</h2><p>{action["description"]}</p>{price}<div class="blog-cta__actions">{buttons}</div></aside>'
        if d.get('action_cta'):
            action=d['action_cta']
            cta=f'<aside class="blog-cta blog-cta--lumos" aria-labelledby="lumos-cta-title"><div><p class="blog-cta__eyebrow">LTS MARKET · LUMOS</p><h2 id="lumos-cta-title">{escape(action["title"])}</h2><p class="blog-cta__description">{escape(action["description"])}</p></div><div class="blog-cta__actions"><a class="button button--primary" href="{escape(action["form_url"],quote=True)}">{escape(action["form_label"])} <span aria-hidden="true">→</span></a><a class="button button--outline" href="tel:+48575254431">{escape(action["call_label"])}</a></div></aside>'
        if d.get('single_cta'):
            action = d['single_cta']
            product_alt = {'pl': 'Laser diodowy LUMOS — widok z przodu', 'ru': 'Диодный лазер LUMOS — вид спереди', 'en': 'LUMOS diode laser — front view'}[lang]
            cta = f'<aside class="blog-cta blog-cta--lumos blog-cta--lumos-product" aria-labelledby="lumos-cta-title"><div class="blog-cta__copy"><p class="blog-cta__eyebrow">{escape(action["label"])}</p><h2 id="lumos-cta-title">{escape(action["title"])}</h2><p class="blog-cta__description">{escape(action["description"])}</p></div><div class="blog-cta__product"><img src="/assets/img/lumos/lumos-front-cta-transparent.webp" width="480" height="480" alt="{escape(product_alt)}" loading="lazy" decoding="async"></div><div class="blog-cta__actions"><a class="button button--primary" data-ai-include="true" href="{escape(action["url"], quote=True)}">{escape(action["button"])}</a></div></aside>'
        if d.get('hide_cta'): cta=''
        if d.get('clinic_guide'):
            labels=CLINIC_LABELS[lang]['cta']
            cta=f'<aside class="blog-cta guide-cta"><h2>{escape(labels[0])}</h2><p>{escape(labels[1])}</p><div class="guide-button-row"><a class="button button--primary" href="{prefix(lang)}kontakt.html">{escape(labels[2])}</a><a class="button button--outline" href="{prefix(lang)}nowe.html">{escape(labels[3])}</a><a class="button button--outline" href="{prefix(lang)}leasing.html">{escape(labels[4])}</a></div></aside>'
        date_html = f'<time datetime="{escape(d["date"], quote=True)}">{".".join(reversed(d["date"].split("-")))}</time> · ' if d.get('date') else ''
        title_html = f' — {escape(d["author_title"])}' if d.get('author_title') else ''
        byline = f'<p class="blog-card__date">{date_html}{escape(d.get("author_display", d["author"]))}{title_html}</p>' if d.get('author') else ''
        if d.get('date_display'):
            byline = f'<p class="blog-card__date">{escape(d["author"])} | <time datetime="{escape(d["date"], quote=True)}">{escape(d["date_display"])}</time></p>'
        if d.get('byline_html'):
            byline = f'<p class="blog-card__date">{d["byline_html"]}</p>'
        intro = f'<div class="blog-prose">{d["intro_html"]}</div>' if d.get('intro_html') else ''
        article_class='blog-article blog-article--partner' if d.get('partner_html') else 'blog-article'
        main=f'<article class="{article_class}"><header class="blog-heading"><p class="section-label">{d["blog"]}</p><h1>{escape(d["title"])}</h1>{byline}<p class="blog-lead">{d["lead"]}</p>{intro}</header>{"" if d.get("gallery_html") else image_tag(d)}{d.get("gallery_html", "")}{toc}<div class="blog-prose">{sections}</div>{cta}<a class="blog-back" href="{route(lang)}">← {d["back"]}</a></article>'
    else:
        cards = []
        for i, post in page_posts(page):
            entry = post[lang]
            words = len(re.sub(r'<[^>]+>', ' ', reading_text(entry)).split())
            if entry.get('clinic_guide'):
                words = len((ROOT / 'content/clinic-guide' / f'{lang}.txt').read_text().split())
            reading = LABELS[lang]['minutes'].format(n=max(1, math.ceil(words / 200)))
            category = entry.get('category', d['blog'])
            date = f'<time class="blog-card__date" datetime="{escape(entry["date"], quote=True)}">{escape(entry["date"])}</time>' if entry.get('date') else ''
            name = author_name(entry, lang)
            card_author = f'<span class="blog-card__date">{escape(name)}</span>' if name else ''
            card_style = ' style="display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden"' if entry.get('card_clamp') else ''
            cards.append(f'<article class="blog-card"><div class="blog-card__meta"><span class="blog-card__category">{escape(category)}</span>{date}{card_author}</div><h2{card_style}><a href="{route(lang,i)}">{escape(entry.get("card_title", entry["title"]))}</a></h2><p class="blog-card__description">{escape(entry.get("card_description", entry["description"]))}</p><footer class="blog-card__footer"><span class="blog-card__reading">{reading}</span><a class="blog-card__link" href="{route(lang,i)}" aria-label="{escape(d["read"]+": "+entry.get("card_title", entry["title"]), quote=True)}">{d["read"]} <span aria-hidden="true">→</span></a></footer></article>')
        pagination = ''
        if PAGE_COUNT > 1:
            links = ''.join(f'<a href="{listing_route(lang,n)}" aria-label="{LABELS[lang]["page"]} {n}"'+(' aria-current="page"' if n == page else '')+f'>{n}</a>' for n in range(1, PAGE_COUNT + 1))
            pagination = f'<nav class="blog-pagination" aria-label="{LABELS[lang]["pages"]}">{links}</nav>'
        main=f'<header class="blog-heading blog-heading--listing"><p class="section-label">LTS Market</p><h1>{d["blog"]}</h1><p class="blog-lead">{d["intro"]}</p></header><div class="blog-grid">'+''.join(cards)+'</div>'+pagination
    output=head+'  <body>'+before+'<main id="main-content" class="blog-main'+(' blog-main--listing' if not article else '')+'"><div class="container">'+breadcrumb+main+'</div></main>'+after
    if article and d.get('gallery_html'):
        output=output.replace('</body>', '<script src="/js/lumos-gallery.js" defer></script></body>')
    if article and d.get('clinic_guide'):
        output=output.replace('</body>','<script src="/js/clinic-guide.js" defer></script></body>')
    output=output.replace('<p class="blog-lead"></p>', '')
    dest=ROOT / (route(lang,article) if article else listing_route(lang,page)).lstrip('/') / 'index.html'
    dest.parent.mkdir(parents=True,exist_ok=True)
    output = link_service_names(output)
    if article and d.get('context_links_only'):
        output = re.sub(r'(<article class="blog-article">)(.*?)(</article>)', lambda m: m[1] + m[2].replace('<a class="service-name-link" href="https://lasertechservice.pl/">Laser Tech Service</a>', 'Laser Tech Service') + m[3], output, flags=re.S)
    dest.write_text(output)

# Route Market's generic blog links locally; retain the explicitly named service blog.
for path in ([] if args.article_only or args.slug else ROOT.rglob('*.html')):
    lang=path.relative_to(ROOT).parts[0]
    lang=lang if lang in ('en','ru') else 'pl'
    source=path.read_text()
    source=re.sub(r'(<a\b[^>]*href=")https://lasertechservice.pl/blog/("[^>]*>\s*(?:Blog|Блог)\s*</a>)',lambda m:m[1]+route(lang)+m[2],source)
    if source != path.read_text():
        path.write_text(source)
related_slugs = {'depilacja-laserowa-jako-biznes', 'jak-kupic-uzywany-laser-do-depilacji-bez-ryzyka'} if args.slug == 'jak-otworzyc-gabinet-kosmetologiczny-w-polsce' and not args.article_only else set()
for lang in DATA:
    for article in range(len(POSTS) + 1):
        if (not args.article_only or article) and (not args.slug or not article or POSTS[article - 1]['pl']['slug'] == args.slug or POSTS[article - 1]['pl']['slug'] in related_slugs):
            build(lang,article)
    if not args.article_only:
        for page in range(2, PAGE_COUNT + 1):
            build(lang,0,page)

if not args.article_only:
    # Keep the existing four-card homepage section in sync with the blog registry.
    # Later entries in the registry win ties, matching publication order.
    for lang in DATA:
        latest = sorted(enumerate(POSTS), key=lambda item: (item[1][lang].get('date', ''), item[0]), reverse=True)[:4]
        home = ROOT / (prefix(lang).lstrip('/') + 'index.html')
        source = home.read_text()
        cards = []
        for index, post in latest:
            entry = post[lang]
            words = len(re.sub(r'<[^>]+>', ' ', reading_text(entry)).split())
            if entry.get('clinic_guide'):
                words = len((ROOT / 'content/clinic-guide' / f'{lang}.txt').read_text().split())
            reading = LABELS[lang]['minutes'].format(n=max(1, math.ceil(words / 200)))
            title = entry.get('home_card_title', entry.get('card_title', entry['title']))
            url = route(lang, index + 1)
            published = date.fromisoformat(entry['date'])
            category = escape(entry.get('home_category', DATA[lang]['blog']))
            name = author_name(entry, lang)
            card_author = f'<span class="blog-card__date">{escape(name)}</span>' if name else ''
            description = escape(entry.get('card_description', entry['description']))
            read = DATA[lang]['read']
            cards.append(f'<article class="blog-card"><div class="blog-card__meta"><span class="blog-card__category">{category}</span><time class="blog-card__date" datetime="{published.isoformat()}">{published:%d.%m.%Y}</time>{card_author}</div><h3><a href="{url}">{escape(title)}</a></h3><p class="blog-card__description">{description}</p><footer class="blog-card__footer"><span class="blog-card__reading">{reading}</span><a class="blog-card__link" href="{url}" aria-label="{escape(read + ": " + title, quote=True)}">{read} <span aria-hidden="true">→</span></a></footer></article>')
        pattern = r'(<section class="home-info-section home-blog home-blog--light" id="latest-articles">.*?<div class="blog-grid">).*?(</div><div class="section-action">)'
        updated, count = re.subn(pattern, lambda match: match[1] + ''.join(cards) + match[2], source, count=1, flags=re.S)
        if count != 1:
            raise ValueError(f'Homepage latest-articles block missing: {home}')
        home.write_text(updated)

if args.article_only:
    print(f'Built {3 if args.slug else len(DATA) * len(POSTS)} localized article pages.')
    sys.exit(0)

# Preserve existing sitemap entries and refresh just the blog routes.
ns='http://www.sitemaps.org/schemas/sitemap/0.9'
xhtml='http://www.w3.org/1999/xhtml'
ET.register_namespace('',ns)
ET.register_namespace('xhtml',xhtml)
tree=ET.parse(ROOT/'sitemap.xml')
base=tree.getroot()
blog_urls={DOMAIN+route(lang,a) for lang in DATA for a in range(len(POSTS) + 1)}
for node in list(base):
    if re.match(r'https://ltsmarket\.pl/(?:en/|ru/)?blog/', node.findtext('{'+ns+'}loc', '')):
        base.remove(node)
for article in range(len(POSTS) + 1):
    for lang in DATA:
        node=ET.SubElement(base,'{'+ns+'}url')
        ET.SubElement(node,'{'+ns+'}loc').text=DOMAIN+route(lang,article)
        for alt in (*DATA,'x-default'):
            ET.SubElement(node,'{'+xhtml+'}link',{'rel':'alternate','hreflang':alt,'href':DOMAIN+route('pl' if alt=='x-default' else alt,article)})
# Pagination remains reachable from HTML navigation, but is not a content document.
ET.indent(tree,space='  ')

tree.write(ROOT/'sitemap.xml',encoding='utf-8',xml_declaration=True)
print(f'Built {len(DATA) * (len(POSTS) + 1)} blog pages and updated navigation and sitemap.')
