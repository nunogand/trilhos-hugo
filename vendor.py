#!/usr/bin/env python3
"""
Descarrega as bibliotecas e a fonte de terceiros para static/assets/vendor/, para o site as servir
do próprio domínio (sem pedidos ao Google Fonts nem a CDNs, com cache longa e sem depender de terceiros).

Uso (a partir da raiz do repositório; precisa de rede só nesta altura):

    python vendor.py            # descarrega o que falta
    python vendor.py --force    # volta a descarregar tudo
    python vendor.py --check    # não usa a rede: confirma que os ficheiros existem e batem com o vendor.lock.json

Os templates (layouts/_partials/vendor.html e head.html) usam as cópias locais se existirem e, se não,
a CDN: por isso o site funciona antes e depois de correr este script. Depois de o correr, versiona
static/assets/vendor/ no git.

Segurança: cada ficheiro é validado (formato) e o seu SHA-256 fica registado em vendor.lock.json no 1.º
download; um download posterior com conteúdo diferente é recusado (--update-lock para o aceitar de propósito).

Licenças: Leaflet (BSD-2-Clause) e Chart.js (MIT) trazem o aviso no próprio ficheiro; o Inter é SIL OFL 1.1
e a licença é descarregada ao lado da fonte. Só usa a biblioteca padrão (Python 3.8+).
"""
import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

LEAFLET = "https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist"
VENDOR_DIR = Path("static/assets/vendor")
LOCK_FILE = "vendor.lock.json"

PNG = b"\x89PNG\r\n\x1a\n"
WOFF2 = b"wOF2"

# (destino dentro de static/assets/vendor/, URL, início esperado do ficheiro, obrigatório)
SOURCES = [
    ("leaflet-1.9.4/leaflet.js", f"{LEAFLET}/leaflet.js", None, True),
    ("leaflet-1.9.4/leaflet.css", f"{LEAFLET}/leaflet.css", None, True),
    ("leaflet-1.9.4/images/layers.png", f"{LEAFLET}/images/layers.png", PNG, True),
    ("leaflet-1.9.4/images/layers-2x.png", f"{LEAFLET}/images/layers-2x.png", PNG, True),
    ("leaflet-1.9.4/images/marker-icon.png", f"{LEAFLET}/images/marker-icon.png", PNG, True),
    ("leaflet-1.9.4/images/marker-icon-2x.png", f"{LEAFLET}/images/marker-icon-2x.png", PNG, True),
    ("leaflet-1.9.4/images/marker-shadow.png", f"{LEAFLET}/images/marker-shadow.png", PNG, True),
    ("chartjs-4.4.1/chart.umd.min.js", "https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js", None, True),
    ("inter/inter-latin-wght-normal.woff2", "https://cdn.jsdelivr.net/fontsource/fonts/inter:vf@5.3.0/latin-wght-normal.woff2", WOFF2, True),
    ("inter/LICENSE.txt", "https://cdn.jsdelivr.net/npm/@fontsource-variable/inter@5.2.5/LICENSE", None, False),
]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def download(url):
    request = urllib.request.Request(url, headers={"User-Agent": "trilhos-vendor/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def validate(dest, data, magic):
    if not data:
        raise ValueError("ficheiro vazio")
    if magic is not None and not data.startswith(magic):
        raise ValueError("formato inesperado (o servidor devolveu outra coisa, por exemplo uma página de erro)")
    if dest.endswith(".js") and data.lstrip()[:1] == b"<":
        raise ValueError("parece HTML, não JavaScript")
    if dest.endswith(".css") and data.lstrip()[:1] == b"<":
        raise ValueError("parece HTML, não CSS")


def load_lock(vendor_dir):
    path = vendor_dir / LOCK_FILE
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def save_lock(vendor_dir, lock):
    vendor_dir.mkdir(parents=True, exist_ok=True)
    text = json.dumps(dict(sorted(lock.items())), indent=2, ensure_ascii=False) + "\n"
    (vendor_dir / LOCK_FILE).write_text(text, encoding="utf-8", newline="\n")


def check(vendor_dir, sources):
    """Sem rede: os ficheiros obrigatórios existem e coincidem com o lock."""
    lock = load_lock(vendor_dir)
    problems = 0
    for dest, _url, _magic, required in sources:
        path = vendor_dir / dest
        if not path.is_file():
            if required:
                print(f"em falta:  {dest}")
                problems += 1
            continue
        expected = lock.get(dest)
        if expected is None:
            print(f"sem hash:  {dest} (não está no {LOCK_FILE})")
            problems += 1
        elif sha256(path.read_bytes()) != expected:
            print(f"ALTERADO:  {dest} (o conteúdo não bate com o {LOCK_FILE})")
            problems += 1
    print("ok" if not problems else f"{problems} problema(s)")
    return 1 if problems else 0


def main(argv=None, sources=None, vendor_dir=None):
    ap = argparse.ArgumentParser(description="Descarrega bibliotecas e fontes de terceiros para static/assets/vendor/.")
    ap.add_argument("--force", action="store_true", help="descarrega mesmo os ficheiros que já existem")
    ap.add_argument("--check", action="store_true", help="não usa a rede; confirma os ficheiros e o lock")
    ap.add_argument("--update-lock", action="store_true", help="aceita conteúdo diferente do registado no lock")
    args = ap.parse_args(argv)
    sources = SOURCES if sources is None else sources
    vendor_dir = VENDOR_DIR if vendor_dir is None else Path(vendor_dir)

    if args.check:
        return check(vendor_dir, sources)

    lock = load_lock(vendor_dir)
    failures = 0
    for dest, url, magic, required in sources:
        path = vendor_dir / dest
        if path.is_file() and not args.force:
            print(f"já existe: {dest}")
            continue
        try:
            data = download(url)
            validate(dest, data, magic)
            digest = sha256(data)
            known = lock.get(dest)
            if known and known != digest and not args.update_lock:
                raise ValueError(f"o conteúdo mudou desde o 1.º download (lock {known[:12]}…, agora {digest[:12]}…); "
                                 "usa --update-lock se for de propósito")
        except Exception as error:  # noqa: BLE001 - queremos continuar e resumir no fim
            level = "ERRO " if required else "aviso"
            print(f"{level}:     {dest}: {error}")
            failures += 1 if required else 0
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".part")
        tmp.write_bytes(data)
        tmp.replace(path)
        lock[dest] = digest
        print(f"descarregado: {dest}  ({len(data) / 1024:.1f} KB, sha256 {digest[:12]}…)")

    save_lock(vendor_dir, lock)
    if failures:
        print(f"\n{failures} ficheiro(s) obrigatório(s) em falta: o site continua a usar a CDN para esses.")
        return 1
    print("\nConcluído. Versiona static/assets/vendor/ no git.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
