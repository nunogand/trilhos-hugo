# Trilhos

Diário fotográfico de trilhos e percursos pedestres: mapa, perfil de elevação e galeria a partir de um ficheiro GPX e de fotografias, num site estático.

O site foi migrado de **Jekyll** para **Hugo**. Este documento explica como se trabalha com o projeto e como a migração foi feita, para que qualquer decisão possa ser revista.

## Índice

1. [Requisitos e comandos](#1-requisitos-e-comandos)
2. [Estrutura do projeto](#2-estrutura-do-projeto)
3. [Como adicionar um trilho](#3-como-adicionar-um-trilho)
4. [Como foi feita a migração](#4-como-foi-feita-a-migração)
5. [Diferenças de comportamento em relação ao Jekyll](#5-diferenças-de-comportamento-em-relação-ao-jekyll)
6. [Contratos entre HTML e JavaScript](#6-contratos-entre-html-e-javascript)
7. [Resolução de problemas](#7-resolução-de-problemas)
8. [Estado e tarefas pendentes](#8-estado-e-tarefas-pendentes)

---

## 1. Requisitos e comandos

- **Hugo 0.170 ou superior** (testado com a documentação da 0.170.1). Desde a 0.170 existe um único binário: já não há edição "extended", e este projeto não precisa dela.
- **Python 3.8+** para o script de estatísticas dos GPX (`gpx_stats.py`, só usa a biblioteca padrão).

```bash
python gpx_stats.py          # 1.º: gera data/gpx/*.json (estatísticas dos GPX) — ver §4, fase 4
hugo server                  # desenvolvimento, com recarregamento (http://localhost:1313)
hugo build --minify          # produção → public/
hugo build --logLevel info   # mostra avisos de funcionalidades descontinuadas
```

A primeira compilação demora mais: o Hugo gera as versões redimensionadas (WebP e original) de cada fotografia e guarda-as em `resources/_gen/`. As seguintes aproveitam essa cache (em CI convém guardá-la).

## 2. Estrutura do projeto

```
hugo.yaml                  configuração (substitui _config.yml)
archetypes/                modelos para "hugo new content"
assets/front/              imagens do slideshow e da página "Sobre" (processadas pelo Hugo)
content/
  _index.md                página de entrada
  sobre.md                 página "Sobre" (o texto é o corpo do ficheiro)
  percursos/_index.md      lista paginada de percursos
  arquivo/_index.md        arquivo com filtros por etiqueta
  trilhos/
    _index.md              agrupa os trilhos (não gera página própria)
    <slug>/                UM TRILHO = UMA PASTA ("page bundle")
      index.md             título, data, etiquetas, texto
      track.gpx            percurso
      IMG_0001.jpg ...     fotografias
data/
  picture.yml              presets de imagem (larguras, formatos, sizes)
  gpx/<slug>.json          estatísticas dos GPX (GERADO por gpx_stats.py; versionar no git)
layouts/
  baseof.html              estrutura comum (blocos: head, header, main, footer, scripts)
  home.html                página de entrada
  sobre.html               página "Sobre"
  404.html
  percursos/section.html   lista paginada
  arquivo/section.html     arquivo com filtros
  trilhos/page.html        página de um trilho
  _partials/               cabeçalho, navegação, cartões, imagens, ...
gpx_stats.py               estatísticas dos GPX → data/gpx/<slug>.json
static/                    copiado tal como está: assets/{css,js,fonts,...}, favicons, manifest
```

## 3. Como adicionar um trilho

```bash
hugo new content trilhos/nome-do-trilho/index.md
```

Depois, **na mesma pasta** `content/trilhos/nome-do-trilho/`, colocar o ficheiro `.gpx` (só um: se houver vários, usa-se o primeiro por ordem alfabética) e as fotografias. Editar o `index.md`:

```yaml
---
title: "Nome do trilho"
date: 2026-12-01
description: "Resumo curto (aparece no cartão e no hero)."
places: [Montanha, Rio]          # etiquetas do arquivo
# cover: IMG_0001.jpg            # opcional: capa fixa. Sem isto, escolhe-se uma foto do bundle
# hero_image: IMG_0002.jpg       # opcional: só para o hero (ficheiro do bundle, de assets/front/ ou URL)
# captions:                      # opcional: legenda por ficheiro
#   IMG_0012.jpg: Ponte sobre o rio
---
Texto opcional do post (Markdown). Se estiver vazio, a secção de texto não aparece.
```

Regras úteis:

- Usa o 1.º `.gpx` por ordem alfabética. As fotografias aparecem na galeria por ordem de nome.
- Os nomes de `captions` podem ter maiúsculas (`IMG_0012.jpg`): o Hugo converte as chaves do front matter para minúsculas e o template já trata disso.
- O nome da pasta é o URL: `/trilhos/nome-do-trilho/`. Usa minúsculas, sem espaços nem acentos.

## 4. Como foi feita a migração

A migração fez-se por fases. Cada uma deixa o repositório num estado coerente.

### Fase 1 — Esqueleto e configuração

| Jekyll | Hugo |
|---|---|
| `_config.yml` | `hugo.yaml` |
| `assets/{css,js,fonts,imgs,hero}`, favicons | `static/` (os URLs mantêm-se: `/assets/css/...`) |
| `assets/front/` | `assets/front/` (**pasta `assets/` do Hugo**, porque só aí as imagens podem ser processadas) |
| `_data/picture.yml` | `data/picture.yml` (inalterado) |
| `site.webmanifest` com front matter | `static/site.webmanifest` estático |
| `jekyll-paginate-v2` (6 por página) | `pagination.pagerSize: 6` |
| `.gitignore` | `public/`, `resources/_gen/`, `.hugo_build.lock` |

Em `hugo.yaml`:

- `locale: pt-PT` (o `languageCode` foi descontinuado na v0.158).
- `disableKinds: [taxonomy, term]` para o Hugo não criar `/tags/` e `/categories/`. As etiquetas (`places`) são lidas diretamente nos templates.
- `markup.goldmark.renderer.unsafe: true` permite HTML dentro do Markdown, como acontecia com o kramdown.

### Fase 2 — Conteúdo

- Cada post de `_posts/` passou a um **page bundle** `content/trilhos/<slug>/index.md`. As fotografias e o GPX vivem na mesma pasta (substitui `fotos/<pasta>/` e o campo `folder:`).
- O front matter perdeu `layout`, `categories`, `folder` e `gpx_file` (este último nunca foi usado; o GPX era procurado na pasta). Ganhou `date:`, que o Jekyll tirava do nome do ficheiro.
- Novos URLs, com **redirecionamentos dos antigos** (`aliases`):

| Jekyll | Hugo |
|---|---|
| `/2018/12/30/marao.html` | `/trilhos/marao/` |
| `/2019/10/29/GR_34.html` | `/trilhos/gr-34/` |
| `/2020/06/21/pelourido.html` | `/trilhos/pelourido/` |
| `/tags/` | `/arquivo/` |
| `/about.html` | `/sobre/` |

- O texto da página "Sobre", que estava dentro do `about.html`, passou a ser o corpo de `content/sobre.md`.

### Fase 3 — Templates (Liquid → Go templates)

A estrutura segue o sistema de templates do Hugo desde a v0.146: ficheiros na raiz de `layouts/`, partials em `_partials/`, e `layouts/<secção>/` para templates específicos de uma secção.

| Jekyll | Hugo |
|---|---|
| `_layouts/default.html`, `_includes/head.html`, `footer.html` | `baseof.html` com blocos + `_partials/head.html`, `footer.html` |
| `index.html` | `home.html` |
| `percursos.html` | `percursos/section.html` |
| `tags.html` | `arquivo/section.html` |
| `about.html` | `sobre.html` (`layout: sobre` no front matter) |
| `_layouts/trilho.html` | `trilhos/page.html` |
| `404.html` | `404.html` |
| `_includes/navigation.html`, `nav_index.html`, `lightbox.html` | `_partials/navigation.html`, `nav-index.html`, `lightbox.html` |
| `_includes/card_post.html` | `_partials/card-post.html` |
| `_includes/front-slideshow.html`, `front-images.html` | `_partials/front-slideshow.html`, `front-images.html` |
| `_includes/resolve-image.html` | `_partials/image-url.html` |

Equivalências de sintaxe mais frequentes:

| Liquid | Go template (Hugo) |
|---|---|
| `{{ 'x' \| relative_url }}` | `{{ "x" \| relURL }}` |
| `{% include x.html a=b %}` | `{{ partial "x.html" (dict "a" b) }}` |
| `{% if site.instagram %}…{% endif %}` | `{{ with site.Params.instagram }}…{{ end }}` |
| `{% for p in posts %}` | `{{ range $posts }}` |
| `site.data.x` | `hugo.Data.x` (`site.Data` foi descontinuado na v0.156) |
| `paginator.posts` | `.Paginate` / `$pager.Pages` |
| `slugify` | `urlize` |
| `page.date \| date: "%d/%m/%Y"` | `.Date.Format "02/01/2006"` |

A `compress.html` (minificação em Liquid) foi substituída por `hugo build --minify`.

#### Os plugins Ruby

| Plugin Jekyll | Substituto |
|---|---|
| `jekyll_picture_tag` | `_partials/picture.html` + `img-set.html`: processamento de imagem nativo do Hugo. Lê os mesmos presets de `data/picture.yml`, gera WebP e o formato original e produz `srcset`/`sizes`. Nunca amplia uma imagem. |
| `random_media.rb` (capas, galeria, slideshow) | Galeria: as imagens do bundle (`bundle-photos.html`). Capa: `cover.html`. Slideshow: `front-images.html`. |
| `gpx_stats.rb` (estatísticas nos cartões) | `gpx_stats.py` gera `data/gpx/<slug>.json`; `_partials/gpx-stats.html` lê-o (ver fase 4). |
| `jekyll-paginate-v2` | Paginação nativa do Hugo. |

### Fase 4 — Estatísticas dos GPX

O Hugo não tem plugins nem geradores, e os templates não podem executar programas externos, por isso o cálculo que o plugin fazia durante o build passou para um passo **antes** do build:

```
content/trilhos/<slug>/*.gpx  →  gpx_stats.py  →  data/gpx/<slug>.json  →  hugo.Data.gpx  →  cartões
```

As chaves do JSON: `distance_km`, `distance_m`, `duration_seconds`, `duration_minutes`, `duration_formatted`, `started_at`, `finished_at`, `date`, `date_formatted`, `elevation_min_m`, `elevation_max_m`, `elevation_gain_m`, `elevation_loss_m`, `point_count`, `segment_count`. As chaves sem valor (GPX sem altitudes ou sem tempos) são omitidas.

Regras de cálculo:
- 1.º GPX por ordem alfabética; namespaces ignorados (GPX 1.0 e 1.1).
- Segmentos: `<trkseg>`; senão `<rte>`; senão todos os `<trkpt>`; senão todos os `<rtept>`.
- Distância por haversine (raio 6 371 000 m), só entre pontos do mesmo segmento.
- Desníveis: soma simples das subidas e descidas entre pontos consecutivos, sem suavização.
- Duração: último instante menos o primeiro; a data é a do primeiro instante, no fuso que o GPX indicar (sem fuso = UTC).
- Arredondamento "meio para longe de zero" (90,5 min → 91 min).

```bash
python gpx_stats.py          # gera/atualiza (só reescreve o que mudou)
python gpx_stats.py --check  # não escreve; falha (exit 1) se estiver desatualizado — útil em CI
python gpx_stats.py --watch  # vigia os GPX; usar numa 2.ª janela com "hugo server"
```

Um GPX inválido não impede os restantes trilhos, mas o script termina com código 1. **Versiona `data/gpx/*.json` no git:** é um ficheiro derivado, pequeno e determinístico, e assim a build de produção corre só com o Hugo.

### Fase 5 — Limpeza

Removido por não ser referenciado por nenhum template, CSS, JS ou conteúdo:

- CSS: `static/assets/css/404.css` (apontava para uma imagem externa) e `about.css`.
- JS: `static/assets/js/percurso.js`, `trail-gallery.js` e `trail-map.js`.
- Imagens: `static/assets/hero/` (7 ficheiros) e `static/assets/imgs/` (9 ficheiros), ≈ 8 MB.
- `scripts/migrar_fotos.py`: ferramenta de uma só utilização, já executada.
- Parâmetros de `hugo.yaml` que nenhum template lê (`email`, `twitter`, `og_image`, `twitter_image`) e chaves de `data/picture.yml` que só faziam sentido noutra ferramenta (`markup`, `nomarkdown`).

Os comentários que descreviam a origem do projeto foram reescritos; este README é o único sítio que conta essa história.

## 5. Diferenças de comportamento em relação ao Jekyll

- **Capa dos trilhos:** estável. Usa `cover:` do front matter e, sem isso, escolhe uma fotografia do bundle pelo hash do nome do trilho. Antes mudava de build para build. Para "baralhar", define `params.trilhos.random_seed` em `hugo.yaml` (qualquer texto) e altera-o quando quiseres.
- **Slideshow da entrada e imagens do "Sobre":** continuam a ser sorteadas em cada build, entre as imagens de `assets/front/`. Com `random_seed` preenchido o sorteio é reproduzível. Podem fixar-se com `slideshow:` no front matter da entrada.
- **Imagens do hero:** as locais são reduzidas a 1920 px e convertidas para WebP (antes usava-se o original).
- **`data-folder`** (só aparece numa mensagem de erro de `trilho.js`) mostra agora `content/trilhos/<slug>/`, o sítio onde falta o GPX.
- **Cartões sem resumo:** já não geram um `<p></p>` vazio.
- **Página 404:** texto traduzido para português (estava em inglês).
- **Etiquetas ordenadas** com `sort` do Hugo (distingue maiúsculas de minúsculas, ao contrário do `sort_natural` do Liquid). Se algum dia houver etiquetas em minúsculas e maiúsculas misturadas, a ordem pode surpreender.
- **`<html lang>`** é `pt-PT` em todas as páginas (antes variava entre `pt` e `pt-PT`).
- **Orientação EXIF:** todas as imagens processadas passam por `images.AutoOrient` antes de serem redimensionadas (miniaturas, lightbox, hero e imagens de fundo), para que fotografias tiradas na vertical não apareçam rodadas.
- **Formatos de imagem:** `avif → webp → original`. A ordem importa: o browser escolhe o primeiro `<source>` que suporta, por isso o AVIF tem de vir antes do WebP. A lightbox usa só o 1.º formato do seu preset (webp).

## 6. Contratos entre HTML e JavaScript

O CSS e o JS não foram alterados: dependem da marcação gerada, por isso estes pontos têm de se manter.

| Script | O que espera |
|---|---|
| `infinite-scroll.js` | `#post-cards > .post-card`, `#load-more` (com `rel="next"`), `#load-more-nav`, `#load-status` |
| `filter.js` | `#archive-grid > .post-card[data-tags="slug1 slug2"]` e `.filter-button[data-filter="slug"]`. Os dois lados usam `urlize`, por isso coincidem mesmo com acentos. |
| `trilho.js` | `main#conteudo[data-gpx][data-folder]`; `button.gallery-item[data-srcset][data-caption]` com um `<img>` com `width`/`height`; `#map`, `#elevationChart`, `#distance`, `#elevationGain`, `#elevationLoss`, `#duration`, `#points`, `#status`, `#page-loader`, `#modal` |
| `site.js` | `#navbar`, `.mobile-toggle`, `.scroll-to-top` |
| `entrada.css` | `.slideshow`, `.slideshow-image` com `--i`, `--slide-count`; ordem `input.menu-control` → `label.caminheiro` → `aside.sidebar` |

## 7. Resolução de problemas

- **Erro de template:** a mensagem do Hugo indica o ficheiro e a linha. Se a versão do Hugo for muito mais recente do que a documentada aqui, procura primeiro funções descontinuadas com `hugo build --logLevel info`.
- **Os cartões não mostram distância/duração:** falta `data/gpx/<slug>.json`; corre `python gpx_stats.py` e lê os avisos (GPX em falta ou inválido).
- **Fotografia rodada:** confirma que o ficheiro tem a etiqueta EXIF de orientação e que a imagem passa por `images.AutoOrient` (ver §5).
- **"preset ... não existe":** o nome passado a `picture.html` tem de existir em `data/picture.yml`.
- **O trilho aparece sem mapa:** não há `.gpx` na pasta do bundle, ou a extensão não é `.gpx`.
- **Uma fotografia não aparece:** confirma que está na pasta do bundle e que é uma imagem processável (JPG, PNG, GIF, WebP, TIFF, BMP). SVG não é processado.
- **Capa ou slideshow vazios:** o aviso `assets/front/ tem N imagem(ns)` aparece na consola; coloca as imagens em `assets/front/` (não em `static/`).
- **Build lenta em CI:** guarda `resources/_gen/` em cache entre execuções.
- **Descontinuações:** `hugo build --logLevel info` lista-as.

## 8. Estado e tarefas pendentes

- [x] **Fase 1** — Esqueleto e configuração
- [x] **Fase 2** — Conteúdo (bundles e aliases)
- [x] **Fase 3** — Templates e partials
- [x] **Fase 4** — `gpx_stats.py` (estatísticas dos GPX)
- [x] **Fase 5** — Limpeza de ficheiros e comentários não utilizados
- [ ] **Fase 6** — Deploy (workflow de CI com a versão do Hugo fixa e o passo do GPX) e domínio.

Antes de publicar, rever os `TODO` de `hugo.yaml`: `baseURL` e `description`.
