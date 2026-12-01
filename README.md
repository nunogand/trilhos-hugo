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
- **Python 3** para os scripts de apoio em `scripts/`.

```bash
hugo server            # desenvolvimento, com recarregamento (http://localhost:1313)
hugo build --minify    # produção → public/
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
  gpx/<slug>.json          estatísticas dos GPX (gerado por script — ver §8)
layouts/
  baseof.html              estrutura comum (blocos: head, header, main, footer, scripts)
  home.html                página de entrada
  sobre.html               página "Sobre"
  404.html
  percursos/section.html   lista paginada
  arquivo/section.html     arquivo com filtros
  trilhos/page.html        página de um trilho
  _partials/               cabeçalho, navegação, cartões, imagens, ...
scripts/
  migrar_fotos.py          move as fotos/GPX de fotos/ para os bundles
static/                    copiado tal como está: assets/{css,js,fonts,...}, favicons, manifest
```

## 3. Como adicionar um trilho

```bash
hugo new content trilhos/nome-do-trilho/index.md
```

Depois, **na mesma pasta** `content/trilhos/nome-do-trilho/`, colocar o ficheiro `.gpx` e as fotografias. Editar o `index.md`:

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
- `scripts/migrar_fotos.py` move as fotografias e os GPX para os bundles (simula por omissão; `--apply` executa, `--copy` copia). Ignora diferenças de maiúsculas nos nomes das pastas, o que resolve o caso `pelourido`/`Pelourido`, que falhava em Linux.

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
| `gpx_stats.rb` (estatísticas nos cartões) | `_partials/gpx-stats.html` lê `data/gpx/<slug>.json`; o ficheiro é gerado por script (**por fazer**, ver §8). |
| `jekyll-paginate-v2` | Paginação nativa do Hugo. |

## 5. Diferenças de comportamento em relação ao Jekyll

- **Capa dos trilhos:** estável. Usa `cover:` do front matter e, sem isso, escolhe uma fotografia do bundle pelo hash do nome do trilho. Antes mudava de build para build. Para "baralhar", define `params.trilhos.random_seed` em `hugo.yaml` (qualquer texto) e altera-o quando quiseres.
- **Slideshow da entrada e imagens do "Sobre":** continuam a ser sorteadas em cada build, entre as imagens de `assets/front/`. Com `random_seed` preenchido o sorteio é reproduzível. Podem fixar-se com `slideshow:` no front matter da entrada.
- **Imagens do hero:** as locais são reduzidas a 1920 px e convertidas para WebP (antes usava-se o original).
- **`data-folder`** (só aparece numa mensagem de erro de `trilho.js`) mostra agora `content/trilhos/<slug>/`, o sítio onde falta o GPX.
- **Cartões sem resumo:** já não geram um `<p></p>` vazio.
- **Página 404:** texto traduzido para português (estava em inglês).
- **Etiquetas ordenadas** com `sort` do Hugo (distingue maiúsculas de minúsculas, ao contrário do `sort_natural` do Liquid). Se algum dia houver etiquetas em minúsculas e maiúsculas misturadas, a ordem pode surpreender.
- **`<html lang>`** é `pt-PT` em todas as páginas (antes variava entre `pt` e `pt-PT`).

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

- **Erro de template ao arrancar:** os templates foram escritos com a documentação da v0.170 mas ainda não foram compilados. A mensagem do Hugo indica o ficheiro e a linha; os candidatos mais prováveis são `picture.html`, `img-set.html` e `card-post.html`.
- **"preset ... não existe":** o nome passado a `picture.html` tem de existir em `data/picture.yml`.
- **O trilho aparece sem mapa:** não há `.gpx` na pasta do bundle, ou a extensão não é `.gpx`.
- **Uma fotografia não aparece:** confirma que está na pasta do bundle e que é uma imagem processável (JPG, PNG, GIF, WebP, TIFF, BMP). SVG não é processado.
- **Capa ou slideshow vazios:** o aviso `assets/front/ tem N imagem(ns)` aparece na consola; coloca as imagens em `assets/front/` (não em `static/`).
- **Build lenta em CI:** guarda `resources/_gen/` em cache entre execuções.
- **Descontinuações:** `hugo build --logLevel info` lista-as.

## 8. Estado e tarefas pendentes

- [x] **Fase 1** — Esqueleto e configuração
- [x] **Fase 2** — Conteúdo (bundles, aliases, script de migração das fotos)
- [x] **Fase 3** — Templates e partials
- [ ] **Fase 4** — `scripts/gpx_stats.py`: gerar `data/gpx/<slug>.json` com `distance_km`, `elevation_max_m`, `duration_formatted`, `date`. Até existir, os cartões não mostram estatísticas (a página do trilho calcula-as no browser e não é afetada).
- [ ] **Fase 5** — Limpeza dos restos do Jekyll: `Gemfile*`, `_plugins/`, `_layouts/`, `_includes/`, `_posts/`, `_data/`, `index_1.html`, `liquid_examples.html`, `code_optimize.md`, `posts.json`, CSS/JS não usados (`404.css`, `trail-map.js`, `trail-gallery.js`, `percurso.js`) e imagens sem referências em `assets/imgs` e `assets/hero`.
- [ ] **Fase 6** — Deploy (workflow de CI com a versão do Hugo fixa e o passo do GPX) e domínio.

Antes de publicar, rever também os `TODO` de `hugo.yaml`: `baseURL`, `description`, `email` e `og_image`.
