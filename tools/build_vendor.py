#!/usr/bin/env python3
"""Baixa as bibliotecas de terceiros usadas pela interface para web/vendor/.

O Polvo não carrega nada da internet ao rodar: este script baixa uma versão fixa, uma vez,
e grava os arquivos junto com o projeto (com a licença de cada um).

    python3 tools/build_vendor.py

- highlight.js (BSD-3-Clause): destaque de sintaxe no diff e no editor de conflitos.
"""
import hashlib
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'web', 'vendor')

FILES = [
    # (url, arquivo de destino)
    ('https://cdn.jsdelivr.net/npm/@highlightjs/cdn-assets@11.10.0/highlight.min.js', 'highlight.min.js'),
    ('https://cdn.jsdelivr.net/npm/@highlightjs/cdn-assets@11.10.0/LICENSE', 'highlight.LICENSE.txt'),
]


def main():
    os.makedirs(OUT, exist_ok=True)
    for url, name in FILES:
        with urllib.request.urlopen(url, timeout=60) as r:
            data = r.read()
        with open(os.path.join(OUT, name), 'wb') as fh:
            fh.write(data)
        print(f'  {name:24} {len(data):>8} bytes  sha256 {hashlib.sha256(data).hexdigest()[:16]}…')
    print(f'Arquivos gravados em {os.path.relpath(OUT, ROOT)}')


if __name__ == '__main__':
    sys.exit(main())
