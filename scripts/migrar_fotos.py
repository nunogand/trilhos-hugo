#!/usr/bin/env python3
"""
Move (ou copia) as fotografias e o GPX de fotos/<pasta>/ para o page bundle
content/trilhos/<slug>/ de cada percurso.

Uso (a partir da raiz do repositório, onde existem fotos/ e content/):

    python scripts/migrar_fotos.py            # simulação (não altera nada)
    python scripts/migrar_fotos.py --apply    # executa (git mv, se for um repositório git)
    python scripts/migrar_fotos.py --apply --copy   # copia em vez de mover

ATENÇÃO: mover as fotos deixa de servir o site Jekyll. Corre isto só no branch do Hugo.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

# pasta antiga em fotos/  →  slug do bundle em content/trilhos/
MAPA = {
    "PR6-Rio-Marao": "marao",
    "GR34-Serra_Amarela": "gr-34",
    "Pelourido": "pelourido",   # o post Jekyll dizia "pelourido"; aqui a comparação ignora maiúsculas
}

IGNORAR = {".ds_store", "thumbs.db", "desktop.ini"}


def encontrar_pasta(raiz: Path, nome: str):
    """Procura raiz/nome ignorando maiúsculas/minúsculas (Windows/macOS vs Linux)."""
    if not raiz.is_dir():
        return None
    for p in raiz.iterdir():
        if p.is_dir() and p.name.lower() == nome.lower():
            return p
    return None


def em_git(repo: Path) -> bool:
    try:
        r = subprocess.run(["git", "-C", str(repo), "rev-parse", "--is-inside-work-tree"],
                           capture_output=True, text=True)
        return r.returncode == 0
    except FileNotFoundError:
        return False


def mover(origem: Path, destino: Path, usar_git: bool, copiar: bool, repo: Path):
    if copiar:
        shutil.copy2(origem, destino)
    elif usar_git:
        r = subprocess.run(["git", "-C", str(repo), "mv", str(origem), str(destino)],
                           capture_output=True, text=True)
        if r.returncode != 0:  # ficheiro não versionado → mv normal
            shutil.move(str(origem), str(destino))
    else:
        shutil.move(str(origem), str(destino))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="executa (por omissão só simula)")
    ap.add_argument("--copy", action="store_true", help="copia em vez de mover")
    ap.add_argument("--repo", default=".", help="raiz do repositório (por omissão: pasta atual)")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    fotos = repo / "fotos"
    destino_raiz = repo / "content" / "trilhos"
    usar_git = em_git(repo)
    erros = 0

    if not fotos.is_dir():
        sys.exit(f"Não existe {fotos}. Corre o script na raiz do repositório.")

    print(("EXECUTAR" if args.apply else "SIMULAÇÃO") + f" · {'copiar' if args.copy else 'mover'}"
          + (" · git" if usar_git and not args.copy else ""))

    usadas = set()
    for antiga, slug in MAPA.items():
        origem = encontrar_pasta(fotos, antiga)
        destino = destino_raiz / slug
        if origem is None:
            print(f"\n✗ fotos/{antiga}/ não existe  → {slug}")
            erros += 1
            continue
        usadas.add(origem.name)
        if not (destino / "index.md").is_file():
            print(f"\n✗ falta {destino / 'index.md'}")
            erros += 1
            continue

        ficheiros = [f for f in sorted(origem.iterdir()) if f.is_file() and f.name.lower() not in IGNORAR]
        subpastas = [d.name for d in origem.iterdir() if d.is_dir()]
        gpx = [f.name for f in ficheiros if f.suffix.lower() == ".gpx"]

        print(f"\n{origem.relative_to(repo)}/  →  {destino.relative_to(repo)}/   ({len(ficheiros)} ficheiros, {len(gpx)} GPX)")
        if len(gpx) == 0:
            print("  ⚠ sem GPX (o mapa e as estatísticas não vão aparecer)")
        if len(gpx) > 1:
            print(f"  ⚠ {len(gpx)} GPX; usa-se o 1.º por ordem alfabética: {sorted(gpx)[0]}")
        if subpastas:
            print(f"  ⚠ sub-pastas ignoradas: {', '.join(subpastas)}")

        for f in ficheiros:
            alvo = destino / f.name
            if alvo.exists():
                print(f"  ⚠ já existe, ignorado: {f.name}")
                continue
            if args.apply:
                mover(f, alvo, usar_git, args.copy, repo)
        if args.apply and not args.copy and not any(origem.iterdir()):
            origem.rmdir()

    outras = [d.name for d in fotos.iterdir() if d.is_dir() and d.name not in usadas]
    if outras:
        print(f"\n⚠ pastas em fotos/ sem correspondência no MAPA: {', '.join(outras)}")

    if not args.apply:
        print("\nNada foi alterado. Repete com --apply para executar.")
    sys.exit(1 if erros else 0)


if __name__ == "__main__":
    main()
