#!/usr/bin/env python3
"""
Estatísticas dos ficheiros GPX dos trilhos.

Para cada page bundle em content/trilhos/<slug>/ que tenha um .gpx, calcula as
estatísticas e escreve data/gpx/<slug>.json. O Hugo lê esse ficheiro em
layouts/_partials/gpx-stats.html (hugo.Data.gpx). Tem de ser corrido ANTES do build.

Uso (a partir da raiz do repositório):

    python gpx_stats.py            # gera/atualiza data/gpx/*.json
    python gpx_stats.py --check    # não escreve; falha (exit 1) se estiver desatualizado
    python gpx_stats.py --watch    # volta a gerar sempre que um GPX mudar (usar com "hugo server")

Regras:
  - usa o 1.º GPX por ordem alfabética, se houver vários;
  - namespaces ignorados (GPX 1.0 e 1.1);
  - segmentos: <trkseg>; senão <rte>; senão todos os <trkpt>; senão todos os <rtept>;
  - distância pela fórmula de haversine (raio da Terra 6 371 000 m), só entre pontos do mesmo segmento;
  - desníveis: soma simples das subidas/descidas entre pontos consecutivos, sem suavização;
  - duração: último instante menos o primeiro (só se houver 2+ instantes e a diferença for positiva);
  - arredondamentos "meio para longe de zero" (90,5 → 91), e não o arredondamento ao par do
    round() do Python (90,5 → 90);
  - "track": traçado simplificado (Douglas–Peucker, no máximo ~500 pontos, coordenadas com 5 casas
    decimais) para o mapa global; uma lista de segmentos, cada um uma lista de [lat, lon].

As chaves sem valor (por exemplo, GPX sem altitudes ou sem tempos) são OMITIDAS do JSON
(não ficam a null), para que os templates possam usar `isset`.

Só usa a biblioteca padrão (Python 3.8+).
"""
import argparse
import json
import math
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

EARTH_RADIUS_METERS = 6_371_000.0

# Traçado simplificado para o mapa global (campo "track")
TRACK_MAX_POINTS = 500
TRACK_TOLERANCES_METERS = (8, 12, 20, 35, 60, 100, 200)   # tolerâncias tentadas, da mais fina à mais grosseira

MONTH_NAMES_PT = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]


class GpxError(Exception):
    """GPX inválido ou sem dados suficientes."""


# --------------------------------------------------------------------------- #
# Arredondamento "meio para longe de zero"
# --------------------------------------------------------------------------- #
def _c_round(x):
    """round() do C: meio para longe de zero."""
    if x >= 0:
        f = math.floor(x)
        return f + 1 if x - f >= 0.5 else f
    f = math.ceil(x)
    return f - 1 if f - x >= 0.5 else f


def round_half_away(x, ndigits=0):
    """Arredonda meio para longe de zero. Sem ndigits devolve int."""
    if ndigits == 0:
        return int(_c_round(x))
    s = 10.0 ** ndigits
    f = _c_round(x * s)
    # correção de representação binária (só pode diferir do round() do Python
    # em empates exatos na última casa)
    if x > 0:
        if (f + 0.5) / s <= x:
            f += 1
    elif (f - 0.5) / s >= x:
        f -= 1
    return f / s


# --------------------------------------------------------------------------- #
# Leitura do GPX
# --------------------------------------------------------------------------- #
def parse_number(value):
    if value is None:
        return None
    try:
        number = float(value.strip())
    except ValueError:
        return None
    return number if math.isfinite(number) else None


_TIME_RE = re.compile(
    r"^\s*(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})(?:[.,](\d+))?"
    r"\s*(Z|UTC|[+-]\d{2}(?::?\d{2})?)?\s*$",
    re.IGNORECASE,
)


def parse_time(value):
    """Instante ISO 8601 → datetime com fuso (sem fuso = UTC, como manda a norma GPX)."""
    if value is None or not value.strip():
        return None
    m = _TIME_RE.match(value)
    if not m:
        return None
    year, month, day, hour, minute, second = (int(m.group(i)) for i in range(1, 7))
    micro = int((m.group(7) or "0")[:6].ljust(6, "0"))
    zone = m.group(8)
    if zone is None or zone.upper() in ("Z", "UTC"):
        tz = timezone.utc
    else:
        sign = -1 if zone[0] == "-" else 1
        digits = zone[1:].replace(":", "")
        tz = timezone(sign * timedelta(hours=int(digits[:2]), minutes=int(digits[2:4] or 0)))
    try:
        return datetime(year, month, day, hour, minute, second, micro, tzinfo=tz)
    except ValueError:
        return None


def parse_points(nodes):
    points = []
    for node in nodes:
        latitude = parse_number(node.get("lat"))
        longitude = parse_number(node.get("lon"))
        if latitude is None or longitude is None:
            continue
        ele = node.find("ele")
        when = node.find("time")
        points.append({
            "latitude": latitude,
            "longitude": longitude,
            "elevation": parse_number(ele.text if ele is not None else None),
            "time": parse_time(when.text if when is not None else None),
        })
    return points


def load_document(path):
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as error:
        raise GpxError(f"XML inválido: {error}") from error
    # remove namespaces para permitir pesquisas simples em GPX 1.0 e 1.1
    for element in root.iter():
        if isinstance(element.tag, str) and "}" in element.tag:
            element.tag = element.tag.split("}", 1)[1]
    return root


def extract_segments(root):
    track_segments = root.findall(".//trkseg")
    if track_segments:
        return [p for p in (parse_points(s.findall("trkpt")) for s in track_segments) if p]

    routes = root.findall(".//rte")
    if routes:
        return [p for p in (parse_points(r.findall("rtept")) for r in routes) if p]

    # fallback: GPX sem trkseg nem rte
    track_points = root.findall(".//trkpt")
    if track_points:
        return [parse_points(track_points)]
    route_points = root.findall(".//rtept")
    if route_points:
        return [parse_points(route_points)]
    return []


# --------------------------------------------------------------------------- #
# Cálculos
# --------------------------------------------------------------------------- #
def radians(degrees):
    return degrees * math.pi / 180.0


def haversine_distance(first, second):
    lat1 = radians(first["latitude"])
    lat2 = radians(second["latitude"])
    d_lat = radians(second["latitude"] - first["latitude"])
    d_lon = radians(second["longitude"] - first["longitude"])
    h = math.sin(d_lat / 2.0) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(d_lon / 2.0) ** 2
    return EARTH_RADIUS_METERS * 2.0 * math.atan2(math.sqrt(h), math.sqrt(1.0 - h))


def _project(segment):
    """Projeção equiretangular local (metros) em torno do 1.º ponto: suficiente para simplificar."""
    lat0 = radians(segment[0]["latitude"])
    lon0 = segment[0]["longitude"]
    kx = math.cos(lat0) * (math.pi / 180.0) * EARTH_RADIUS_METERS
    ky = (math.pi / 180.0) * EARTH_RADIUS_METERS
    return [((p["longitude"] - lon0) * kx, (p["latitude"] - segment[0]["latitude"]) * ky) for p in segment]


def simplify_indices(xy, tolerance):
    """Douglas–Peucker iterativo: índices dos pontos a manter (sempre o 1.º e o último)."""
    n = len(xy)
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        ax, ay = xy[a]
        dx, dy = xy[b][0] - ax, xy[b][1] - ay
        length2 = dx * dx + dy * dy
        farthest, index = -1.0, -1
        for i in range(a + 1, b):
            px, py = xy[i][0] - ax, xy[i][1] - ay
            if length2 == 0:
                distance = math.hypot(px, py)
            else:
                t = max(0.0, min(1.0, (px * dx + py * dy) / length2))
                distance = math.hypot(px - t * dx, py - t * dy)
            if distance > farthest:
                farthest, index = distance, i
        if farthest > tolerance:
            keep[index] = True
            stack.append((a, index))
            stack.append((index, b))
    return [i for i, k in enumerate(keep) if k]


def simplified_track(segments, max_points=TRACK_MAX_POINTS):
    """Lista de segmentos simplificados ([[lat, lon], ...]) com no máximo ~max_points pontos no total."""
    projected = [(s, _project(s)) for s in segments if len(s) >= 2]
    result = []
    for tolerance in TRACK_TOLERANCES_METERS:
        result = []
        for segment, xy in projected:
            kept = simplify_indices(xy, tolerance)
            result.append([[round(segment[i]["latitude"], 5), round(segment[i]["longitude"], 5)] for i in kept])
        if sum(len(s) for s in result) <= max_points:
            return result
    # último recurso: amostragem uniforme (percursos enormes ou muito ruidosos)
    total = sum(len(s) for s in result) or 1
    step = math.ceil(total / max_points)
    return [s[::step] if s[::step][-1] == s[-1] else s[::step] + [s[-1]] for s in result]


def pairs(segment):
    return zip(segment, segment[1:])


def format_duration(seconds):
    if seconds is None:
        return None
    total_minutes = round_half_away(seconds / 60.0)
    hours, minutes = divmod(total_minutes, 60)
    return f"{hours}h {minutes:02d}m" if hours > 0 else f"{minutes}m"


def format_gpx_date(when):
    if when is None:
        return None
    return f"{when.day} de {MONTH_NAMES_PT[when.month - 1]} de {when.year}"


def iso8601(when):
    """ISO 8601 com segundos inteiros; "Z" para UTC."""
    text = when.replace(microsecond=0).isoformat()
    return text[:-6] + "Z" if text.endswith("+00:00") else text


def calculate_stats(path):
    root = load_document(path)
    segments = extract_segments(root)
    if not segments:
        raise GpxError("O GPX não contém trkseg, trkpt ou rtept válidos.")

    point_count = sum(len(s) for s in segments)
    if point_count < 2:
        raise GpxError("O GPX contém menos de dois pontos válidos.")

    total_distance = sum(haversine_distance(a, b) for s in segments for a, b in pairs(s))

    all_points = [p for s in segments for p in s]
    elevations = [p["elevation"] for p in all_points if p["elevation"] is not None]

    gain = loss = 0.0
    for segment in segments:
        for a, b in pairs(segment):
            if a["elevation"] is None or b["elevation"] is None:
                continue
            difference = b["elevation"] - a["elevation"]
            if difference > 0:
                gain += difference
            elif difference < 0:
                loss += abs(difference)

    timestamps = sorted(p["time"] for p in all_points if p["time"] is not None)
    started_at = timestamps[0] if timestamps else None
    finished_at = timestamps[-1] if timestamps else None

    duration_seconds = None
    if len(timestamps) >= 2:
        seconds = (timestamps[-1] - timestamps[0]).total_seconds()
        duration_seconds = seconds if seconds > 0 else None

    stats = {
        "distance_km": round_half_away(total_distance / 1000.0, 2),
        "distance_m": round_half_away(total_distance),
        "duration_seconds": None if duration_seconds is None else round_half_away(duration_seconds),
        "duration_minutes": None if duration_seconds is None else round_half_away(duration_seconds / 60.0),
        "duration_formatted": format_duration(duration_seconds),
        "started_at": iso8601(started_at) if started_at else None,
        "finished_at": iso8601(finished_at) if finished_at else None,
        "date": started_at.strftime("%Y-%m-%d") if started_at else None,
        "date_formatted": format_gpx_date(started_at),
        "elevation_min_m": round_half_away(min(elevations)) if elevations else None,
        "elevation_max_m": round_half_away(max(elevations)) if elevations else None,
        "elevation_gain_m": round_half_away(gain),
        "elevation_loss_m": round_half_away(loss),
        "point_count": point_count,
        "segment_count": len(segments),
        "track": simplified_track(segments),
    }
    return {k: v for k, v in stats.items() if v is not None}


# --------------------------------------------------------------------------- #
# Projeto Hugo
# --------------------------------------------------------------------------- #
def log(level, message):
    print(f"Trilhos: [{level}] {message}", flush=True)


def front_matter_title(index_md):
    try:
        text = index_md.read_text(encoding="utf-8")
    except OSError:
        return None
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    if not m:
        return None
    t = re.search(r"^title:\s*(.+?)\s*$", m.group(1), re.M)
    return t.group(1).strip("\"'") if t else None


def find_gpx(bundle):
    files = [p for p in bundle.iterdir() if p.is_file() and p.suffix.lower() == ".gpx"]
    return sorted(files, key=lambda p: p.name)


def render_json(stats):
    """JSON legível: os valores simples com indentação e cada segmento do traçado numa só linha."""
    scalars = {k: v for k, v in stats.items() if k != "track"}
    text = json.dumps(scalars, ensure_ascii=False, indent=2)
    if "track" in stats:
        segments = ",\n    ".join(json.dumps(s, separators=(",", ":")) for s in stats["track"])
        text = text[:-2] + ',\n  "track": [\n    ' + segments + "\n  ]\n}"
    return text + "\n"


def run(repo, check=False):
    """Devolve (nº de erros, nº de ficheiros desatualizados)."""
    bundles_dir = repo / "content" / "trilhos"
    out_dir = repo / "data" / "gpx"
    if not bundles_dir.is_dir():
        log("erro", f"Não existe {bundles_dir}. Corre o script na raiz do repositório.")
        raise SystemExit(2)

    errors = stale = written = unchanged = 0
    expected = set()

    for bundle in sorted(p for p in bundles_dir.iterdir() if p.is_dir()):
        if not (bundle / "index.md").is_file():
            continue
        slug = bundle.name
        gpx_files = find_gpx(bundle)
        if not gpx_files:
            log("aviso", f"Sem GPX em content/trilhos/{slug}/")
            continue

        gpx = gpx_files[0]  # vários GPX: o primeiro alfabeticamente
        if len(gpx_files) > 1:
            log("aviso", f"{slug}: {len(gpx_files)} GPX; a usar {gpx.name}")

        try:
            stats = calculate_stats(gpx)
        except (GpxError, OSError) as error:
            log("erro", f"Erro em {gpx.relative_to(repo)}: {error}")
            errors += 1
            continue

        expected.add(slug)
        target = out_dir / f"{slug}.json"
        content = render_json(stats)
        current = target.read_text(encoding="utf-8") if target.is_file() else None

        if current == content:
            unchanged += 1
        elif check:
            log("desatualizado", f"{target.relative_to(repo)}")
            stale += 1
            continue
        else:
            out_dir.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8", newline="\n")
            written += 1

        title = front_matter_title(bundle / "index.md") or slug
        log("info", f"{title}: {stats['distance_km']} km, "
                    f"{stats.get('duration_formatted', 'N/D')}, "
                    f"máx. {stats.get('elevation_max_m', 'N/D')} m, "
                    f"{stats.get('date_formatted', 'N/D')}")

    if out_dir.is_dir():
        for orphan in sorted(out_dir.glob("*.json")):
            if orphan.stem not in expected:
                log("aviso", f"{orphan.relative_to(repo)} não tem trilho/GPX correspondente (pode apagar-se)")

    if not check:
        log("info", f"{written} escrito(s), {unchanged} sem alterações, {errors} erro(s)")
    return errors, stale


def signature(repo):
    sig = []
    for gpx in sorted((repo / "content" / "trilhos").glob("*/*")):
        if gpx.is_file() and gpx.suffix.lower() == ".gpx":
            st = gpx.stat()
            sig.append((str(gpx), st.st_mtime_ns, st.st_size))
    return sig


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Gera data/gpx/<slug>.json a partir dos GPX dos trilhos.")
    ap.add_argument("--repo", default=".", help="raiz do repositório (por omissão: pasta atual)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="não escreve; falha se os JSON estiverem desatualizados")
    mode.add_argument("--watch", action="store_true", help="vigia os GPX e regenera quando mudarem")
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()

    if args.watch:
        run(repo)
        last = signature(repo)
        log("info", "A vigiar os GPX (Ctrl+C para sair)...")
        try:
            while True:
                time.sleep(1.0)
                now = signature(repo)
                if now != last:
                    last = now
                    run(repo)
        except KeyboardInterrupt:
            return 0

    errors, stale = run(repo, check=args.check)
    return 1 if (errors or stale) else 0


if __name__ == "__main__":
    sys.exit(main())
