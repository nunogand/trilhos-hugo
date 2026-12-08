#!/usr/bin/env python3
"""
Prepara as fotografias para o repositório ("masters"): o que o site realmente usa, sem o peso do original.

O site nunca serve mais do que 2560 px de largura, mas uma foto da câmara (14 MP, JPEG q98) pesa ~7 MB.
Este script gera, a partir do original, um JPEG:
  - com os píxeis já endireitados (a orientação EXIF é aplicada e a etiqueta deixa de ser necessária);
  - com o lado maior limitado (por omissão 2560 px) e qualidade 85, progressivo e otimizado (~1 MB);
  - com um EXIF mínimo: data e hora da captura (o que o site usa para ordenar as fotografias e as colocar
    no mapa), autor e direitos. O resto (MakerNote, miniatura, número de série da câmara...) é retirado.
  - SEM GPS, a não ser que se use --keep-gps. Num repositório público o GPS fica visível para qualquer pessoa.
    (O Hugo também só lê o GPS das fotografias se imaging.meta.fields o incluir; ver README.)
O perfil de cor (ICC), se existir, mantém-se.

Uso (precisa do Pillow: pip install pillow):

    # a partir dos originais, fora do repositório (o fluxo recomendado)
    python prepare_photos.py ~/fotos/marao -o content/trilhos/marao

    # fotografias que já estão no repositório: substitui-as, guardando antes os originais
    python prepare_photos.py content/trilhos --in-place --backup ../originais
    python prepare_photos.py assets/front --in-place --backup ../originais --long-edge 3000

    python prepare_photos.py ... --dry-run     # só mostra o que faria
    python prepare_photos.py ... --keep-gps    # mantém o GPS
    python prepare_photos.py ... --force       # reprocessa mesmo o que já está preparado

Ficheiros já preparados (lado maior dentro do limite, sem rotação pendente, sem MakerNote nem GPS) são
ignorados, por isso correr o script outra vez não volta a comprimir (e a degradar) as imagens.
Só trata JPEG (.jpg/.jpeg); o resto é ignorado.
"""
import argparse
import io
import os
import shutil
import sys
from pathlib import Path

try:
    from PIL import Image, ImageOps
except ImportError:  # pragma: no cover
    sys.exit("Falta o Pillow. Instala-o com:  pip install pillow")

JPEG_EXTENSIONS = {".jpg", ".jpeg"}
DEFAULT_LONG_EDGE = 2560
DEFAULT_QUALITY = 85

ORIENTATION = 0x0112
EXIF_IFD = 0x8769
GPS_IFD = 0x8825
MAKER_NOTE = 0x927C
# IFD0: Artist, Copyright, DateTime
KEEP_IFD0 = (0x013B, 0x8298, 0x0132)
# Exif IFD: DateTimeOriginal, DateTimeDigitized, OffsetTime, OffsetTimeOriginal, OffsetTimeDigitized,
# SubSecTime, SubSecTimeOriginal, SubSecTimeDigitized
KEEP_EXIF = (0x9003, 0x9004, 0x9010, 0x9011, 0x9012, 0x9290, 0x9291, 0x9292)
# Um EXIF mínimo (data + GPS) cabe folgadamente em 4 KB; um da câmara tem dezenas de KB
PREPARED_EXIF_MAX_BYTES = 4096


def minimal_exif(exif, keep_gps):
    """EXIF só com o que o site usa (e, opcionalmente, o GPS)."""
    out = Image.Exif()
    for tag in KEEP_IFD0:
        if tag in exif:
            out[tag] = exif[tag]
    sub = exif.get_ifd(EXIF_IFD)
    kept = {tag: sub[tag] for tag in KEEP_EXIF if tag in sub}
    if kept:
        out.get_ifd(EXIF_IFD).update(kept)
    if keep_gps:
        gps = exif.get_ifd(GPS_IFD)
        if gps:
            out.get_ifd(GPS_IFD).update(dict(gps))
    return out


def is_prepared(path, long_edge, keep_gps):
    """Já é um master? (nada a fazer, e reprocessar só a degradaria)"""
    with Image.open(path) as im:
        if max(im.size) > long_edge:
            return False
        exif = im.getexif()
        if exif.get(ORIENTATION, 1) not in (0, 1):
            return False
        if MAKER_NOTE in exif.get_ifd(EXIF_IFD):
            return False
        if exif.get_ifd(GPS_IFD) and not keep_gps:
            return False
        return len(im.info.get("exif", b"")) <= PREPARED_EXIF_MAX_BYTES


def render(path, long_edge, quality, keep_gps):
    """Devolve os bytes do JPEG preparado e as dimensões finais."""
    with Image.open(path) as im:
        exif = im.getexif()
        icc = im.info.get("icc_profile")
        im = ImageOps.exif_transpose(im)          # aplica a orientação aos píxeis
        im.load()
    if im.mode not in ("RGB", "L"):
        im = im.convert("RGB")
    scale = long_edge / max(im.size)
    if scale < 1:
        im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.LANCZOS)
    kwargs = {"quality": quality, "optimize": True, "progressive": True}
    if im.mode == "RGB":
        kwargs["subsampling"] = "4:2:0"
    if icc:
        kwargs["icc_profile"] = icc
    exif_bytes = minimal_exif(exif, keep_gps).tobytes()
    if exif_bytes:
        kwargs["exif"] = exif_bytes
    buffer = io.BytesIO()
    im.save(buffer, "JPEG", **kwargs)
    return buffer.getvalue(), im.size


def find_inputs(paths):
    """(ficheiro, base) — base é a pasta a partir da qual se espelha a estrutura no destino."""
    found = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_file() and f.suffix.lower() in JPEG_EXTENSIONS:
                    found.append((f, p))
        elif p.is_file():
            if p.suffix.lower() in JPEG_EXTENSIONS:
                found.append((p, p.parent))
            else:
                print(f"ignorado (não é JPEG): {p}")
        else:
            print(f"não existe: {p}", file=sys.stderr)
    return found


def backup_path(backup_dir, src):
    try:
        rel = src.resolve().relative_to(Path.cwd().resolve())
    except ValueError:
        rel = Path(src.parent.name) / src.name
    return Path(backup_dir) / rel


def mb(n):
    return f"{n / 1e6:.2f} MB"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Prepara fotografias (masters) para o repositório.",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("paths", nargs="+", help="ficheiros ou pastas (recursivo) com JPEG")
    dest = ap.add_mutually_exclusive_group(required=True)
    dest.add_argument("-o", "--output", help="pasta de destino (mantém os nomes; espelha as subpastas)")
    dest.add_argument("--in-place", action="store_true", help="substitui os ficheiros (exige --backup ou --no-backup)")
    ap.add_argument("--backup", help="com --in-place: pasta onde guardar os originais antes de os substituir")
    ap.add_argument("--no-backup", action="store_true", help="com --in-place: substituir sem guardar os originais")
    ap.add_argument("--long-edge", type=int, default=DEFAULT_LONG_EDGE, help=f"lado maior em px (por omissão {DEFAULT_LONG_EDGE})")
    ap.add_argument("--quality", type=int, default=DEFAULT_QUALITY, help=f"qualidade JPEG (por omissão {DEFAULT_QUALITY})")
    ap.add_argument("--keep-gps", action="store_true", help="mantém o GPS no EXIF (por omissão retira-se)")
    ap.add_argument("--force", action="store_true", help="reprocessa mesmo o que já está preparado")
    ap.add_argument("--dry-run", action="store_true", help="não escreve nada; mostra o que faria")
    args = ap.parse_args(argv)

    if args.in_place and not (args.backup or args.no_backup):
        ap.error("--in-place substitui os ficheiros: indica --backup PASTA para guardar os originais, ou --no-backup")
    if args.backup and args.no_backup:
        ap.error("--backup e --no-backup são incompatíveis")
    if not 1 <= args.quality <= 100 or args.long_edge < 64:
        ap.error("valores de --quality (1-100) ou --long-edge (≥ 64) inválidos")

    inputs = find_inputs(args.paths)
    if not inputs:
        print("Nenhum JPEG encontrado.")
        return 0

    before = after = processed = skipped = errors = 0
    for src, base in inputs:
        try:
            size = src.stat().st_size
            if args.in_place:
                target = src
            else:
                target = Path(args.output) / src.relative_to(base)
            if not args.force and is_prepared(src, args.long_edge, args.keep_gps):
                print(f"já preparada: {src}")
                skipped += 1
                if not args.in_place and not args.dry_run and not target.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)      # fora do sítio: leva-a tal como está
                    shutil.copy2(src, target)
                continue

            data, (w, h) = render(src, args.long_edge, args.quality, args.keep_gps)
            before += size
            after += len(data)
            processed += 1
            print(f"{src}  →  {target}: {mb(size)} → {mb(len(data))}  ({w}×{h})")
            if args.dry_run:
                continue
            if args.in_place and args.backup:
                saved = backup_path(args.backup, src)
                saved.parent.mkdir(parents=True, exist_ok=True)
                if not saved.exists():
                    shutil.copy2(src, saved)
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".part")
            tmp.write_bytes(data)
            stat = src.stat()
            os.utime(tmp, (stat.st_atime, stat.st_mtime))      # mantém a data do ficheiro
            tmp.replace(target)
        except Exception as error:  # noqa: BLE001 - uma imagem estragada não pára as outras
            print(f"ERRO em {src}: {error}", file=sys.stderr)
            errors += 1

    print(f"\n{processed} preparada(s), {skipped} já preparada(s), {errors} erro(s)."
          + (f" {mb(before)} → {mb(after)} ({100 - 100 * after / before:.0f}% menos)." if before else "")
          + ("  [simulação: nada foi escrito]" if args.dry_run else ""))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
