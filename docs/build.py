#!/usr/bin/env python3
"""
Сборка сайта DentAs на трёх языках.

Исходники лежат в src/ — редактировать нужно только их:
    src/i18n.js            словарь всех коротких текстов
    src/index.html         разметка главной
    src/blog/*.html        статьи; тексты статей лежат прямо в разметке
                           тремя блоками <article class="prose" data-only="ru|kz|en">

Результат (всё остальное создаётся заново, править бесполезно):
    index.html, blog/*.html        русская версия
    kz/index.html, kz/blog/*.html  казахская
    en/index.html, en/blog/*.html  английская
    sitemap.xml, robots.txt

Запуск:  python build.py
"""

import io, json, os, re, shutil, subprocess, sys
from datetime import date

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, 'src')

# ВАЖНО: заменить на боевой домен — из него строятся canonical и hreflang.
SITE_URL = 'https://dentas.kz'

# Превью, пока домен не согласован: страницы отдаются с noindex, чтобы незаверенный
# дизайн не попал в поиск. Перед запуском на боевом домене — False.
PREVIEW = True

LANGS = ['ru', 'kz', 'en']
PREFIX = {'ru': '', 'kz': 'kz/', 'en': 'en/'}      # ru — корень сайта
HTML_LANG = {'ru': 'ru', 'kz': 'kk', 'en': 'en'}   # kk — код казахского по BCP 47
CHIP = {'ru': 'РУС', 'kz': 'ҚАЗ', 'en': 'ENG'}
PAGES = ['index.html', 'blog/implant-vs-bridge.html',
         'blog/early-caries.html', 'blog/wisdom-tooth.html']


def load_dict():
    """Словарь живёт в JS-файле — читаем его через node, чтобы не было второй копии."""
    out = subprocess.run(
        ['node', '-e', 'global.window={};require(process.argv[1]);'
                       'process.stdout.write(JSON.stringify(window.T))',
         os.path.join(SRC, 'i18n.js')],
        capture_output=True, text=True, encoding='utf-8')
    if out.returncode != 0:
        sys.exit('не прочитать src/i18n.js:\n' + out.stderr)
    return json.loads(out.stdout)


# Элемент с data-t: <tag ... data-t="ключ" ...>что угодно</tag>.
# Вложенных одноимённых тегов внутри таких элементов нет, поэтому нежадного
# поиска до ближайшего закрывающего тега достаточно; результат проверяется в check().
EL = re.compile(r'<(\w+)([^>]*\sdata-t="([^"]+)"[^>]*)>(.*?)</\1>', re.S)
ATTRS = [('data-t-ph', 'placeholder'), ('data-t-al', 'aria-label'),
         ('data-t-alt', 'alt'), ('data-t-ti', 'title'), ('data-t-content', 'content'), ('data-t-lead', 'data-lead')]
PROSE = re.compile(r'[ \t]*<article class="prose" data-only="(\w+)"( hidden)?>.*?</article>\n?', re.S)


def strip_marker(attrs, name):
    return re.sub(r'\s%s="[^"]*"' % name, '', attrs)


def translate(html, d, lang):
    def one(m):
        tag, attrs, key, inner = m.groups()
        if key not in d:
            sys.exit('нет ключа %s в языке %s' % (key, lang))
        return '<%s%s>%s</%s>' % (tag, strip_marker(attrs, 'data-t'), d[key], tag)
    html = EL.sub(one, html)

    for marker, target in ATTRS:
        def attr(m, marker=marker, target=target):
            key = m.group(1)
            if key not in d:
                sys.exit('нет ключа %s в языке %s' % (key, lang))
            return ' %s="%s"' % (target, d[key].replace('"', '&quot;'))
        # сначала убираем уже стоящий целевой атрибут, затем подставляем перевод
        html = re.sub(r'\s%s="([^"]*)"(\s%s="[^"]*")?' % (marker, target), attr, html)
    return html


def keep_prose(html, lang):
    """В выдачу идёт только текст статьи на нужном языке, остальные удаляются."""
    def one(m):
        if m.group(1) != lang:
            return ''
        body = m.group(0).replace(' data-only="%s"' % lang, '').replace(' hidden>', '>', 1)
        return body
    return PROSE.sub(one, html)


def lang_switch(page, lang, root):
    links = []
    for L in LANGS:
        href = root + PREFIX[L] + page
        cls = ' class="on"' if L == lang else ''
        cur = ' aria-current="true"' if L == lang else ''
        links.append('        <a href="%s" hreflang="%s"%s%s>%s</a>'
                     % (href, HTML_LANG[L], cls, cur, CHIP[L]))
    return ('<div class="lang" role="group" aria-label="%s">\n%s\n      </div>'
            % (LANG_LABEL[lang], '\n'.join(links)))


def pretty(page):
    """Главная адресуется как /kz/, а не /kz/index.html — иначе два адреса на одну страницу."""
    return '' if page == 'index.html' else page


def alternates(page, lang, root):
    p = pretty(page)
    tags = ['<meta name="robots" content="noindex">'] if PREVIEW else []
    tags.append('<link rel="canonical" href="%s/%s%s">' % (SITE_URL, PREFIX[lang], p))
    for L in LANGS:
        tags.append('<link rel="alternate" hreflang="%s" href="%s/%s%s">'
                    % (HTML_LANG[L], SITE_URL, PREFIX[L], p))
    tags.append('<link rel="alternate" hreflang="x-default" href="%s/%s">' % (SITE_URL, p))
    return '\n'.join(tags)


def check(path, html):
    left = re.findall(r'data-t[-\w]*="[^"]*"', html) + re.findall(r'\{\{\w+\}\}', html)
    if left:
        sys.exit('в %s остались необработанные метки: %s' % (path, left[:5]))
    if html.count('<article class="prose"') != (1 if '/blog/' in path.replace('\\', '/') else 0):
        sys.exit('в %s не тот набор текстов статьи' % path)


def build():
    T = load_dict()
    global LANG_LABEL
    LANG_LABEL = {L: T[L]['aria.lang'] for L in LANGS}

    # старые сборки сносим, чтобы не оставалось страниц от прошлых запусков
    for L in ('kz', 'en'):
        shutil.rmtree(os.path.join(ROOT, L), ignore_errors=True)

    written = []
    for lang in LANGS:
        for page in PAGES:
            src = io.open(os.path.join(SRC, page), encoding='utf-8').read()
            depth = page.count('/') + (1 if PREFIX[lang] else 0)
            root = '../' * depth

            html = keep_prose(src, lang)
            html = html.replace('{{LANGSWITCH}}', lang_switch(page, lang, root))
            html = translate(html, T[lang], lang)
            html = html.replace('{{ROOT}}', root)
            html = html.replace('<html lang="ru">', '<html lang="%s">' % HTML_LANG[lang], 1)
            html = html.replace('<link rel="stylesheet"',
                                alternates(page, lang, root) + '\n<link rel="stylesheet"', 1)

            out = os.path.join(ROOT, PREFIX[lang].rstrip('/'), page)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            check(out, html)
            io.open(out, 'w', encoding='utf-8', newline='\n').write(html)
            written.append((lang, page))

    today = date.today().isoformat()
    blocks = []
    for lang, page in written:
        alts = ''.join(
            '    <xhtml:link rel="alternate" hreflang="%s" href="%s/%s%s"/>\n'
            % (HTML_LANG[L], SITE_URL, PREFIX[L], pretty(page)) for L in LANGS)
        blocks.append('  <url>\n    <loc>%s/%s%s</loc>\n    <lastmod>%s</lastmod>\n%s  </url>'
                      % (SITE_URL, PREFIX[lang], pretty(page), today, alts))
    io.open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8', newline='\n').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n%s\n</urlset>\n' % '\n'.join(blocks))

    io.open(os.path.join(ROOT, 'robots.txt'), 'w', encoding='utf-8', newline='\n').write(
        'User-agent: *\nDisallow: /\n' if PREVIEW else
        'User-agent: *\nAllow: /\nDisallow: /src/\n\nSitemap: %s/sitemap.xml\n' % SITE_URL)

    print('собрано страниц: %d' % len(written))
    for lang, page in written:
        print('  /' + PREFIX[lang] + pretty(page))
    print('sitemap.xml, robots.txt — домен %s (поменять в SITE_URL)' % SITE_URL)
    if PREVIEW:
        print('PREVIEW: страницы с noindex, robots.txt закрыт. Перед боевым запуском — PREVIEW = False')


if __name__ == '__main__':
    build()
