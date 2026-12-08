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
python gpx_stats.py          # 1.º: gera data/gpx/*.json (estatísticas, traçado e perfil dos GPX) — ver §4, fase 4
python prepare_photos.py ORIGINAIS -o content/trilhos/NOME   # prepara as fotografias (pip install pillow) — ver "Fotografias"
python vendor.py             # 1 vez: copia Leaflet, Chart.js e a fonte Inter para static/assets/vendor/ (ver "Desempenho")
python -m unittest discover -p "test_*.py"   # testes do gpx_stats.py (opcional)
hugo server                  # desenvolvimento, com recarregamento (http://localhost:1313)
hugo build --minify          # produção → public/ (CSS/JS minificados e com hash no nome)
hugo build --logLevel info   # mostra avisos de funcionalidades descontinuadas
```

A primeira compilação demora mais: o Hugo gera as versões redimensionadas (WebP e original) de cada fotografia e guarda-as em `resources/_gen/`. As seguintes aproveitam essa cache (em CI convém guardá-la).

## 2. Estrutura do projeto

```
hugo.yaml                  configuração (substitui _config.yml)
archetypes/                modelos para "hugo new content"
assets/
  css/ js/                 CSS e JS próprios (minificados e com hash em produção; ver "Desempenho")
  front/                   imagens do slideshow e da página "Sobre" (processadas pelo Hugo)
content/
  _index.md                página de entrada
  sobre.md                 página "Sobre" (o texto é o corpo do ficheiro)
  percursos/_index.md      lista paginada de percursos
  mapa/_index.md           mapa global e totais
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
  rss.xml                  feed RSS (/index.xml): só os trilhos, com imagem e descrição
  robots.txt               permite tudo e aponta para o sitemap
  percursos/section.html   lista paginada
  arquivo/section.html     arquivo com filtros
  trilhos/page.html        página de um trilho
  _partials/               cabeçalho, navegação, cartões, imagens, ...
gpx_stats.py               estatísticas e traçado simplificado dos GPX → data/gpx/<slug>.json
test_gpx_stats.py          testes do script anterior
vendor.py                  copia as bibliotecas e a fonte de terceiros para static/assets/vendor/
test_vendor.py             testes do script anterior
prepare_photos.py          prepara as fotografias para o repositório (masters de ≈ 1 MB)
test_prepare_photos.py     testes do script anterior
static/                    copiado tal como está: assets/fonts/, assets/vendor/ (vendor.py), favicons, manifest
```

## 3. Como adicionar um trilho

```bash
hugo new content trilhos/nome-do-trilho/index.md
```

Depois, **na mesma pasta** `content/trilhos/nome-do-trilho/`, colocar o ficheiro `.gpx` (só um: se houver vários, usa-se o primeiro por ordem alfabética) e as fotografias **já preparadas** (ver "Fotografias"). Editar o `index.md`:

```yaml
---
title: "Nome do trilho"
date: 2026-12-01
description: "Resumo curto (aparece no cartão e no hero)."
places: [Montanha, Rio]          # etiquetas do arquivo
# cover: IMG_0001.jpg            # opcional: capa fixa. Sem isto, escolhe-se uma foto do bundle
# hero_image: IMG_0002.jpg       # opcional: só para o hero (ficheiro do bundle, de assets/front/ ou URL)
# share_image: IMG_0003.jpg      # opcional: imagem de partilha em redes sociais (por omissão, a capa)
# photo_offset: 0                # opcional: minutos a somar à hora EXIF das fotografias (ver "Fotografias no mapa")
# captions:                      # opcional: legenda por ficheiro
#   IMG_0012.jpg: Ponte sobre o rio
---
Texto opcional do post (Markdown). Se estiver vazio, a secção de texto não aparece.
```

Regras úteis:

- Usa o 1.º `.gpx` por ordem alfabética. As fotografias aparecem na galeria por ordem de nome.
- Os nomes de `captions` podem ter maiúsculas (`IMG_0012.jpg`): o Hugo converte as chaves do front matter para minúsculas e o template já trata disso.
- O nome da pasta é o URL: `/trilhos/nome-do-trilho/`. Usa minúsculas, sem espaços nem acentos.

### Partilha e SEO

`_partials/seo.html` acrescenta a cada página (exceto à 404, que leva `noindex`) o link canónico, a ligação ao feed RSS, as etiquetas Open Graph (`og:*`) e as Twitter Cards (`summary_large_image` quando há imagem). A `meta description` continua em `head.html` e `home.html`.

- **Imagem de partilha:** um JPEG de 1200×630, recortado e com a orientação EXIF corrigida, gerado pelo Hugo (`_partials/share-image.html`). Escolhe-se por esta ordem: `share_image` do front matter → capa do trilho → `params.share_image` de `hugo.yaml` → 1.ª imagem (por nome) de `assets/front/`.
- **Descrição:** `description` do front matter; num trilho sem ela, um resumo calculado do GPX (*"Percurso de 28,15 km, 8h 12m, altitude máxima 1365 m."*); em último caso `params.description`. Nas redes sociais é cortada aos 200 caracteres.
- **Trilhos:** `og:type` é `article`, com `article:published_time` e um `article:tag` por etiqueta de `places`.
- **Twitter/X:** `params.twitter` (por exemplo `@nunogand`) vira `twitter:site`.
- **Feed `/index.xml`:** só os 20 trilhos mais recentes, com a imagem e a descrição (`layouts/rss.xml`). Se apagares esse ficheiro, o Hugo volta ao feed por omissão, que inclui todas as páginas.
- **`robots.txt`:** permite tudo e indica o `sitemap.xml` (gerado pelo Hugo).

Todos estes URLs são absolutos e derivam do `baseURL` de `hugo.yaml`. Com o valor de exemplo (`https://example.com/`), as pré-visualizações apontam para `example.com`: define o domínio real antes de publicar.

### Funcionalidades do diário

**Galeria por data de captura.** As fotografias aparecem por ordem da data EXIF (as sem data ficam no fim, por nome), não pelo nome do ficheiro. Sem legenda própria (`captions`), a legenda da lightbox é a data e hora da captura (*21/06/2020, 09:14*), e o texto alternativo passa a *"Fotografia 3 de 25 — Parque da Lameira"*; com legenda própria, serve para ambos.

**Fotografias no mapa.** Cada fotografia ganha um marcador (uma câmara) no mapa do trilho; clicar abre-a na lightbox. A posição vem, por esta ordem:
1. do **GPS da câmara**, se a fotografia o tiver e o Hugo o ler (por omissão não lê: ver abaixo);
2. senão, do **ponto do GPX mais próximo da hora da captura**. Só são colocadas fotografias tiradas dentro do intervalo do GPX (com 10 minutos de folga).

Fotografias a menos de 25 m umas das outras partilham um marcador com o número delas. A camada "Fotografias" liga-se e desliga-se no controlo de camadas do mapa.

**O GPS não funciona por omissão.** O Hugo ignora os campos GPS do EXIF (`Meta.Lat` e `Meta.Long` devolvem 0) a menos que a configuração os inclua, e o `prepare_photos.py` também os retira das fotografias. Por isso, com a configuração por omissão as fotografias são sempre colocadas pela hora da captura. Para usar o GPS da câmara, juntam-se as duas coisas: preparar as fotografias com `--keep-gps` e acrescentar a `hugo.yaml`:

```yaml
imaging:
  meta:
    fields: ['**']
    sources: [exif, iptc]
```

Isto aumenta o tempo e a cache do build, e publica as coordenadas no HTML (`data-lat`/`data-lon`) e, nas fotografias do repositório, no EXIF dos ficheiros.

A hora EXIF é a hora local do relógio da câmara, sem fuso. O Hugo interpreta-a no `timeZone` de `hugo.yaml` (`Europe/Lisbon`) para a comparar com as horas (UTC) do GPX. Se o relógio da câmara estava desacertado ou noutro fuso, corrige com `photo_offset` no front matter do trilho, em minutos (por exemplo, `photo_offset: -60` se as fotografias aparecem uma hora adiantadas). O caption da lightbox mostra a hora EXIF tal como o Hugo a lê, o que ajuda a acertar o valor.

**Descarregar GPX.** O cartão de estatísticas tem um botão com o GPX do trilho (o mesmo que desenha o mapa).

**Percurso anterior/seguinte e relacionados.** No fim de cada trilho: ligações para o anterior e o seguinte (por data) e até 3 percursos relacionados, ordenados pelo número de etiquetas `places` em comum e, em empate, pelos mais recentes.

**Mapa global (`/mapa/`).** Todos os percursos num só mapa, com uma cor por ano (a legenda liga e desliga cada ano), mais os totais (percursos, distância, desnível positivo, tempo, ponto mais alto, percurso mais longo), um resumo por ano e a lista de percursos. Os traçados vêm do campo `track` de `data/gpx/*.json`: o Hugo junta-os num único `data/tracks.<hash>.json` que o `mapa.js` carrega. Se os JSON forem anteriores a esta funcionalidade (sem `track`), corre `python gpx_stats.py`.

**Filtros do arquivo no URL.** Já existiam: a seleção fica em `?etiquetas=rio,floresta`.

### Desempenho

**Hero responsivo.** O fundo do hero e da secção com fotografia já não é uma só imagem de 1920 px num `style` inline: `_partials/hero-head.html` gera, no `<head>`, uma versão WebP para cada largura de ecrã (hero 960/1440/1920 px, secção 800/1280/1600 px; nunca amplia) e **pré-carrega** só a do ecrã atual, com prioridade alta. O visual (gradiente, imagem fixa) não mudou: continua a ser CSS.

**Imagens remotas.** Um `hero_image` ou `section_image` que seja um URL (por exemplo, Picsum ou Unsplash) é descarregado no build, tratado como uma imagem local e servido pelo próprio site, em vez de o browser ir buscá-lo a outro domínio (e, no Picsum, seguir um redireccionamento). Se o download falhar, o Hugo avisa e usa o URL original. Fica em cache; para forçar um novo download, apaga a cache do Hugo.

**CSS e JS próprios** estão em `assets/css/` e `assets/js/`. Em produção (`hugo build`) são minificados e ganham o hash no nome (`/css/trilhos.3f2a….css`), o que permite configurar no servidor cache de um ano (`Cache-Control: public, max-age=31536000, immutable`) sem nunca servir uma versão desatualizada. Em `hugo server` não se minifica, para depurar. As ligações vêm de `_partials/asset.html`.

**Fontes e bibliotecas próprias.** A fonte Abel já é servida pelo site e pré-carregada. Para tirar também o Inter (Google Fonts) e o Leaflet e o Chart.js (CDNs), corre **uma vez** `python vendor.py` e versiona `static/assets/vendor/`. O script valida os ficheiros e guarda os seus hashes em `vendor.lock.json`; `python vendor.py --check` verifica-os sem rede. Os templates usam as cópias locais se existirem e, se não, a CDN, por isso o site funciona antes e depois. Sem o Inter local, mantém-se o pedido ao Google Fonts (só para o Inter). Licenças: Leaflet (BSD-2-Clause) e Chart.js (MIT) trazem o aviso no próprio ficheiro; o Inter é SIL OFL 1.1 e a licença é descarregada ao lado da fonte.

**O GPX deixou de ser descarregado.** A página do trilho recebe o traçado simplificado e o perfil em linha (`<script id="track-data">`, ≈ 15 a 20 KB, em vez de centenas de KB de XML que alguns servidores nem comprimem) e as estatísticas escritas no HTML. O mapa, o gráfico e as fotografias usam esses dados, e o GPX completo só é descarregado por quem carregar em "Descarregar GPX". Sem o `profile` nos JSON de `data/gpx/` (gerados antes), o `trilho.js` volta a ler o GPX. As estatísticas aparecem agora com vírgula decimal (*28,15 km*), como nos cartões. Com este ficheiro, a colocação das fotografias no mapa passou a **interpolar** entre amostras em vez de escolher a mais próxima.

### Fotografias: peso do repositório e do build

**Masters em vez de originais.** Uma fotografia da câmara (14 MP, JPEG q98) pesa ≈ 7 MB e o site nunca serve mais de 2560 px de largura. `prepare_photos.py` (precisa do Pillow: `pip install pillow`) gera a partir do original um JPEG com os píxeis endireitados, o lado maior em 2560 px, qualidade 85, progressivo, com um EXIF mínimo (data da captura, autor e direitos) e **sem GPS**: ≈ 1 MB por foto, ou seja, 86 % menos. Nas tuas 9 fotografias, de 62,5 MB para 8,8 MB.

```bash
# fluxo recomendado: os originais ficam FORA do repositório (disco externo, nuvem, ou a pasta "originais/", que o git ignora)
python prepare_photos.py ~/fotos/marao -o content/trilhos/marao

# fotografias que já estão no repositório: substitui-as e guarda antes os originais
python prepare_photos.py content/trilhos --in-place --backup ../originais
python prepare_photos.py assets/front --in-place --backup ../originais --long-edge 3000
```

Opções: `--long-edge`, `--quality`, `--keep-gps`, `--dry-run` (só mostra) e `--force`. Ficheiros já preparados são ignorados, por isso correr o script outra vez não volta a comprimir. **Guarda os originais:** o script trabalha sobre cópias, mas com `--in-place --no-backup` o original perde-se. Com 25 fotografias por trilho, um trilho pesa ≈ 26 MB em vez de 174 MB, e o repositório só chega a 1 GB (o limite recomendado pelo GitHub) com ≈ 38 trilhos, em vez de ≈ 6. Se os originais já estiverem no histórico do git, reduzi-los agora não encolhe o `.git`.

**Menos variantes por imagem (e o AVIF mantém-se).** Em `data/picture.yml`:

| Preset | Antes | Agora |
|---|---|---|
| Miniatura da galeria | AVIF + WebP + JPEG × 5 larguras (15 ficheiros) | AVIF + WebP × 480/800/1100 (6) |
| Cartão (e cartão vertical, que reutiliza os mesmos) | × 6 larguras (18) | × 360/720/1100 (6) |
| Lightbox | WebP × 800/1280/1920/2560 (4) | WebP × 1280/1920/2560 (3) |
| Slideshow | AVIF + WebP + JPEG × 4 larguras (12 por imagem) | AVIF + WebP × 960/1920/2560 (6) |

Tirou-se o JPEG (todos os browsers atuais suportam WebP, que fica como recurso) e as larguras que quase nunca eram escolhidas. Por foto da galeria, de 19 para 9 ficheiros publicados. Se o original for mais largo do que a maior versão gerada mas não passar da maior pedida (uma foto vertical de 1707 px com larguras até 2560), junta-se a largura original em vez de ficar nos 1280 px.

**O AVIF mantém-se, e custa pouco.** À velocidade por omissão do Hugo (`imaging.avif.encoderSpeed: 10`, a mais rápida), codificar um AVIF custa cerca de 1,7 vezes o tempo de um WebP e poupa ≈ 21 % nos bytes (medido nos teus ficheiros com a mesma velocidade). Não baixes o `encoderSpeed`: a 6, o AVIF ficava só 2 % mais pequeno e demorava 13 a 15 vezes mais. Mesmo assim, o `hugo build` só é rápido se tiver a cache `resources/_gen`: se a CI não a guardar, todas as imagens são codificadas de novo em cada deploy. Em GitHub Actions:

```yaml
- uses: actions/cache@v4
  with:
    path: resources/_gen
    key: hugo-imagens-${{ hashFiles('content/**/*.JPG', 'content/**/*.jpg', 'assets/front/**', 'data/picture.yml', 'hugo.yaml') }}
    restore-keys: hugo-imagens-
```

Medido com os teus ficheiros (codificadores do Pillow; os do Hugo diferem, mas as proporções valem): por foto da galeria, ≈ 2,8 MB e 19 ficheiros antes, ≈ 2,1 MB e 9 agora; por capa, ≈ 3,2 MB e 21 ficheiros antes, ≈ 1,2 MB e 9 agora.

**Cache de ficheiros estáticos.** Configura no servidor ou na CDN: HTML com revalidação, e `immutable` de um ano para `/css/*`, `/js/*` e as imagens geradas (têm hash no nome).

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

As chaves do JSON: `distance_km`, `distance_m`, `duration_seconds`, `duration_minutes`, `duration_formatted`, `started_at`, `finished_at`, `date`, `date_formatted`, `elevation_min_m`, `elevation_max_m`, `elevation_gain_m`, `elevation_loss_m`, `point_count`, `segment_count`, `track`, `profile`. As chaves sem valor (GPX sem altitudes ou sem tempos) são omitidas. O `track` é o traçado simplificado para o mapa global (Douglas–Peucker, no máximo ≈ 500 pontos, desvio ≈ 8 m face ao percurso real, 4 a 9 KB por trilho); o `profile` são 300 amostras igualmente espaçadas em distância (`[distância m, altitude m, lat, lon, segundos desde started_at]`, com altitude e segundos a `null` quando o GPX não os tem), para o gráfico de altitude e para colocar as fotografias; as estatísticas usam sempre os pontos originais.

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
- **Orientação EXIF:** as fotografias preparadas por `prepare_photos.py` já têm os píxeis endireitados e o Hugo não faz nada. As que ainda tenham uma orientação EXIF de 2 a 8 (fotografias novas, sem preparar) passam por `images.AutoOrient` antes de serem redimensionadas (`_partials/oriented.html`), em todas as variantes: miniaturas, lightbox, hero e imagens de fundo.
- **Formatos de imagem:** `avif → webp → original`. A ordem importa: o browser escolhe o primeiro `<source>` que suporta, por isso o AVIF tem de vir antes do WebP. A lightbox usa só o 1.º formato do seu preset (webp).

## 6. Contratos entre HTML e JavaScript

O CSS e o JS não foram alterados: dependem da marcação gerada, por isso estes pontos têm de se manter.

| Script | O que espera |
|---|---|
| `infinite-scroll.js` | `#post-cards > .post-card`, `#load-more` (com `rel="next"`), `#load-more-nav`, `#load-status` |
| `filter.js` | `#archive-grid > .post-card[data-tags="slug1 slug2"]` e `.filter-button[data-filter="slug"]`. Os dois lados usam `urlize`, por isso coincidem mesmo com acentos. |
| `trilho.js` | `script#track-data` (JSON do trilho: `track`, `profile`, `started_at`; sem ele lê o GPX de `data-gpx`); `main#conteudo[data-gpx][data-folder]`; `main#conteudo[data-photo-offset]`; `button.gallery-item[data-srcset][data-caption]` (opcionais: `data-taken`, `data-lat`, `data-lon`, para os marcadores no mapa) com um `<img>` com `width`/`height`; `#map`, `#elevationChart`, `#distance`, `#elevationGain`, `#elevationLoss`, `#duration`, `#points`, `#status`, `#page-loader`, `#modal` |
| `mapa.js` | `#global-map[data-tracks]`, `#map-legend`, `#map-status`; o JSON de `data-tracks` é uma lista de `{title, url, date, year, km, duration, track}` |
| `map-layers.js` | define `createTileLayers()`, usada por `trilho.js` e `mapa.js` (carregar depois do Leaflet) |
| `site.js` | `#navbar`, `.mobile-toggle`, `.scroll-to-top` |
| `entrada.css` | `.slideshow`, `.slideshow-image` com `--i`, `--slide-count`; ordem `input.menu-control` → `label.caminheiro` → `aside.sidebar` |

## 7. Resolução de problemas

- **Erro de template:** a mensagem do Hugo indica o ficheiro e a linha. Se a versão do Hugo for muito mais recente do que a documentada aqui, procura primeiro funções descontinuadas com `hugo build --logLevel info`.
- **Os cartões não mostram distância/duração:** falta `data/gpx/<slug>.json`; corre `python gpx_stats.py` e lê os avisos (GPX em falta ou inválido).
- **A pré-visualização de partilha está errada ou desatualizada:** as redes sociais guardam a imagem e o texto em cache. Depois de publicar ou alterar, força a atualização no Facebook Sharing Debugger ou no LinkedIn Post Inspector. Confirma também o `baseURL`.
- **Uma fotografia não aparece no mapa:** o trilho não tem GPX com horas e (sem `--keep-gps` e sem `imaging.meta`) o GPS não conta; ou foi tirada a mais de 10 minutos do intervalo do GPX; ou o relógio da câmara estava noutro fuso (usa `photo_offset`). A consola do browser indica quantas fotografias foram colocadas.
- **A galeria não segue a ordem esperada:** a ordem é a da data EXIF. Fotografias editadas ou exportadas sem EXIF ficam no fim, por nome.
- **O mapa global está vazio:** os `data/gpx/*.json` não têm o campo `track`; corre `python gpx_stats.py`.
- **Fotografia rodada:** se a fotografia foi preparada com `prepare_photos.py`, os píxeis já devem estar endireitados (corre-o com `--force` a partir do original). Se é nova e não foi preparada, confirma que tem a etiqueta EXIF de orientação (`_partials/oriented.html` aplica-a).
- **"preset ... não existe":** o nome passado a `picture.html` tem de existir em `data/picture.yml`.
- **O trilho aparece sem mapa:** não há `.gpx` na pasta do bundle, ou a extensão não é `.gpx`.
- **Uma fotografia não aparece:** confirma que está na pasta do bundle e que é uma imagem processável (JPG, PNG, GIF, WebP, TIFF, BMP). SVG não é processado.
- **O hero aparece sem imagem:** o fundo vem do `<style>` que `hero-head.html` escreve no `<head>`; confirma que o `hero_image` existe (bundle, `assets/front/`, caminho desde `assets/` ou URL descarregável). Num URL remoto o aviso *Não foi possível descarregar…* indica o motivo (sem rede, 404…).
- **O site fica sem estilos ou sem JavaScript:** os ficheiros têm hash no nome e mudam a cada alteração; limpa a cache do browser e confirma que `hugo build` correu até ao fim. Em `hugo server` não há minificação nem hash.
- **`vendor.py` falhou:** corre-o com rede; os ficheiros obrigatórios em falta continuam a vir da CDN. `--update-lock` só se uma alteração de conteúdo for de propósito.
- **Capa ou slideshow vazios:** o aviso `assets/front/ tem N imagem(ns)` aparece na consola; coloca as imagens em `assets/front/` (não em `static/`).
- **Build lenta em CI:** guarda `resources/_gen/` em cache entre execuções.
- **Descontinuações:** `hugo build --logLevel info` lista-as.

## 8. Estado e tarefas pendentes

- [x] **Fase 1** — Esqueleto e configuração
- [x] **Fase 2** — Conteúdo (bundles e aliases)
- [x] **Fase 3** — Templates e partials
- [x] **Fase 4** — `gpx_stats.py` (estatísticas dos GPX)
- [x] **Fase 5** — Limpeza de ficheiros e comentários não utilizados
- [x] **Desempenho** — hero responsivo, CSS/JS com hash, fontes e bibliotecas próprias (`vendor.py`), GPX substituído pelo perfil
- [ ] **Fase 6** — Deploy (workflow de CI com a versão do Hugo fixa e o passo do GPX) e domínio.

Antes de publicar, rever os `TODO` de `hugo.yaml`: `baseURL` (usado também no canonical, no `og:image`, no feed RSS e no sitemap) e `description`.
