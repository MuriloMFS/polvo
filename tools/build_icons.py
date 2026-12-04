#!/usr/bin/env python3
"""Gera web/icons.js a partir do Lucide (https://lucide.dev, licença ISC).

O Polvo não carrega nada da internet ao rodar: este script baixa só os ícones usados,
uma vez, e grava o desenho de cada um em web/icons.js (que vai junto com o projeto).

    python3 tools/build_icons.py            # usa a versão fixada abaixo

Para trocar um ícone, mude o nome do Lucide no mapa ICONS e rode de novo.
Nomes disponíveis: https://lucide.dev/icons
"""
import os
import re
import sys
import urllib.request

VERSION = '0.460.0'
BASE = f'https://cdn.jsdelivr.net/npm/lucide-static@{VERSION}'

# nome usado no Polvo -> nome do ícone no Lucide
ICONS = {
    'pull': 'arrow-down-to-line',
    'push': 'arrow-up-from-line',
    'fetch': 'refresh-cw',
    'branch': 'git-branch',
    'merge': 'git-merge',
    'rebase': 'git-compare-arrows',
    'pr': 'git-pull-request',
    'git-commit': 'git-commit-horizontal',
    'cherry': 'cherry',
    'squash': 'combine',
    'stash': 'archive',
    'pop': 'archive-restore',
    'search': 'search',
    'terminal': 'square-terminal',
    'folder': 'folder',
    'folder-plus': 'folder-plus',
    'file': 'file',
    'repo': 'book-marked',
    'home': 'house',
    'settings': 'settings',
    'activity': 'activity',
    'user': 'user',
    'lock': 'lock',
    'plus': 'plus',
    'minus': 'minus',
    'x': 'x',
    'check': 'check',
    'dot': 'circle-dot',
    'alert': 'triangle-alert',
    'info': 'info',
    'tree': 'list-tree',
    'list': 'list',
    'sort': 'arrow-down-wide-narrow',
    'pencil': 'pencil',
    'edit': 'square-pen',
    'arrow-right': 'arrow-right',
    'arrow-up': 'arrow-up',
    'caret-down': 'chevron-down',
    'chevron-down': 'chevron-down',
    'chevron-up': 'chevron-up',
    'chevron-right': 'chevron-right',
    'trash': 'trash-2',
    'cloud': 'cloud',
    'laptop': 'laptop',
    'globe': 'globe',
    'tag': 'tag',
    'copy': 'copy',
    'history': 'history',
    'reset': 'rotate-ccw',
    'undo': 'undo-2',
    'redo': 'redo-2',
    'download': 'download',
    'external': 'external-link',
    'eye': 'eye',
    'eye-off': 'eye-off',
    'solo': 'crosshair',
    'blame': 'user-round-search',
    'grip': 'grip-horizontal',
}

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'web', 'icons.js')


def get(path):
    with urllib.request.urlopen(f'{BASE}/{path}', timeout=30) as r:
        return r.read().decode('utf-8')


def inner(svg):
    m = re.search(r'<svg[^>]*>(.*)</svg>', svg, re.S)
    if not m:
        raise ValueError('SVG inesperado')
    body = re.sub(r'\s+', ' ', m.group(1)).strip()
    return re.sub(r'\s*/>', '/>', re.sub(r'>\s+<', '><', body))


def main():
    license_text = get('LICENSE').strip()
    shapes = {}
    for ours, lucide in sorted(ICONS.items()):
        shapes[ours] = inner(get(f'icons/{lucide}.svg'))
        print(f'  {ours:14} <- {lucide}')
    lines = ['// Ícones do Lucide v%s (https://lucide.dev), gerados por tools/build_icons.py. Não edite à mão.' % VERSION,
             '/*', *[(' * ' + l).rstrip() for l in license_text.splitlines()], ' */',
             'window.POLVO_ICONS = {']
    for k in sorted(shapes):
        lines.append(f"  '{k}': '{shapes[k]}',")
    lines.append('};')
    with open(OUT, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\n'.join(lines) + '\n')
    print(f'{len(shapes)} ícones gravados em {os.path.relpath(OUT, ROOT)}')


if __name__ == '__main__':
    sys.exit(main())
