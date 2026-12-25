# Embedding the toys in your own site

The four toys are static pages under `site/`. They need no build step, no server code and no GitHub Pages. Machine-readable details are in [`manifest.json`](manifest.json).

```
site/
  index.html            optional landing page
  fair-lines/index.html state solver + borderless US   (uses a Blob Web Worker)
  draw/index.html       draw your own districts
  regions/index.html    re-draw the states             (one data file, 0.3 MB; a second, 0.02 MB,
                                                     when a visitor opens the votes)
  mesh/index.html       mesh to map                   (one state file and one mesh file per state opened)
  compare/index.html    compare the maps              (numbers of all states; two files per state opened)
  skin.css, fonts/      shared colours and web fonts, loaded by the four toys as ../skin.css
  data/                 shared JSON, 61.8 MB: <ST>.json x50, graphs/<ST>.json and shapes/<ST>.json (real borders),
                        national.json, national_borders.json, national_counties.json, us.json, us_sizefn.json,
                        borderless.json and borderless_votes.json (regions), cities.json, layers/<ST>.json, regions/<ST>.json (draw),
                        mesh/<ST>.json x44 (mesh), compare/numbers.json and compare/<ST>.json x44 (compare).
                        No page reads borderless_plan.json: it is there for recounts.
  img/                  screenshots
```

Every URL inside `site/` is relative (no leading slash), so the folder works under any mount path such as `/projects/redistricting/`. `scripts/verify_site.py` tests exactly that.

## The one data setting

All fetches go through one base URL, resolved in this order:

1. `window.REDISTRICTING_DATA_BASE`, set by a script in the toy page that runs before the toy's own script
2. default `../data/`, relative to the toy page, i.e. `site/data/`

The URL of a toy cannot change this setting. Earlier versions read a `?data-base=<url>` query parameter; it was removed, because any link could then make the toy load data from a foreign host on your site.

A trailing slash is added if missing. An absolute base must send CORS headers (`Access-Control-Allow-Origin: *`); jsDelivr and most object stores do.

## Recipe (a): copy `site/` into your static dir

Copy the whole folder, keeping `data/`, `skin.css` and `fonts/` next to the toy folders.

```
cp -r site  <your-site>/public/projects/redistricting      # Astro/Next public/, Hugo static/, Eleventy passthrough, ...
```

Then link or iframe each toy:

```html
<a href="/projects/redistricting/fair-lines/">State solver</a>
<a href="/projects/redistricting/draw/">Draw your own</a>
<a href="/projects/redistricting/regions/">Re-draw the states</a>
<a href="/projects/redistricting/mesh/">Mesh to map</a>
<a href="/projects/redistricting/compare/">Compare the maps</a>
```

```html
<iframe src="/projects/redistricting/fair-lines/#PA" title="State solver: districts with equal people"
        width="100%" style="aspect-ratio:4/3; min-height:640px; border:0" loading="lazy"
        sandbox="allow-scripts allow-same-origin allow-downloads" allow="clipboard-write" referrerpolicy="no-referrer"></iframe>

<iframe src="/projects/redistricting/draw/" title="Draw your own districts"
        width="100%" style="aspect-ratio:4/3; min-height:720px; border:0" loading="lazy"
        sandbox="allow-scripts allow-same-origin" referrerpolicy="no-referrer"></iframe>

<iframe src="/projects/redistricting/regions/" title="Re-draw the states"
        width="100%" style="aspect-ratio:4/3; min-height:640px; border:0" loading="lazy"
        sandbox="allow-scripts allow-same-origin allow-downloads" allow="clipboard-write" referrerpolicy="no-referrer"></iframe>

<iframe src="/projects/redistricting/mesh/" title="Mesh to map"
        width="100%" style="aspect-ratio:4/3; min-height:640px; border:0" loading="lazy"
        sandbox="allow-scripts allow-same-origin" referrerpolicy="no-referrer"></iframe>

<iframe src="/projects/redistricting/compare/" title="Compare the maps"
        width="100%" style="aspect-ratio:4/3; min-height:640px; border:0" loading="lazy"
        sandbox="allow-scripts allow-same-origin" referrerpolicy="no-referrer"></iframe>
```

If your generator rewrites or hashes static files, exclude this folder from processing; the pages are single-file and contain inline script and style that must stay intact.

## Recipe (b): iframe the pages, data from jsDelivr

Host the pages yourself but leave out the 62 MB of data: `rsync -a --exclude data site/ <dest>/`. (The pages cannot be iframed from jsDelivr itself, which serves HTML as plain text.) Point the toys at jsDelivr with one line in the `index.html` of `fair-lines/`, `draw/` and `regions/`, right after `<meta charset="utf-8">`:

```html
<script>window.REDISTRICTING_DATA_BASE = "https://cdn.jsdelivr.net/gh/domattioli/redistricting@COMMIT_OR_TAG/site/data/";</script>
```

Then iframe your copies:

```html
<iframe src="/projects/redistricting/fair-lines/#PA"
        title="State solver" width="100%" style="aspect-ratio:4/3; min-height:640px; border:0" loading="lazy"
        sandbox="allow-scripts allow-same-origin allow-downloads" allow="clipboard-write" referrerpolicy="no-referrer"></iframe>

<iframe src="/projects/redistricting/draw/?state=OH"
        title="Draw your own districts" width="100%" style="aspect-ratio:4/3; min-height:720px; border:0" loading="lazy"
        sandbox="allow-scripts allow-same-origin" referrerpolicy="no-referrer"></iframe>
```

Replace `COMMIT_OR_TAG` with a full commit hash or a tag. Do not use a branch name in production: jsDelivr caches branch URLs for up to 12 hours. Check a pin with `curl -I https://cdn.jsdelivr.net/gh/domattioli/redistricting@COMMIT_OR_TAG/site/data/us.json` (expect 200 and `access-control-allow-origin: *`). The largest file, `national.json`, is 9.3 MB; jsDelivr's documented per-file limit for GitHub is 20 MB.

Status: the jsDelivr URL was not reachable from the environment this repo was prepared in (outbound proxy returned 403), so the CDN path was only exercised against a CORS-enabled local server standing in for the CDN. The repository is public, which jsDelivr requires.

## Recipe (c): link out

If you serve nothing, link to the repository and let visitors run it locally (`python -m http.server -d site 8000`):

```html
<a href="https://github.com/domattioli/redistricting#run-locally">Redistricting toys (source and run instructions)</a>
```

## Iframe attributes: why these

- `sandbox="allow-scripts allow-same-origin"`: scripts are required; same-origin is required so the page can fetch its data from your origin and so the Blob Web Worker (national solve) starts. The state solver also offers its map as a picture to save, which needs `allow-downloads`. The toys open no popups, forms or top-level navigation, so none of those sandbox tokens are needed. In `localStorage` they keep the key `theme` (`light` or `dark`), so a site on the same origin can set the starting theme; the state solver also keeps the visitor's last maps and settings (keys that start with `fairlines.`). Nothing is sent anywhere. Note that scripts plus same-origin on a same-origin page lets the framed page remove its own sandbox, so the sandbox only protects when the toys are hosted on a different origin than your site (recipe b with the pages on a separate subdomain).
- `allow="clipboard-write"`: the "Copy link" button of the state solver and of Re-draw the states needs it when the toy is on another origin. No other Permissions-Policy feature (camera, geolocation, fullscreen, ...) is used.
- `referrerpolicy="no-referrer"`: nothing needs the referrer.
- Height: use `min-height` as above; the pages are fixed-layout dashboards, not auto-sizing, so there is no `postMessage` resize protocol.
- Both recipes above are exercised by `scripts/verify_site.py` (same-origin host, and a cross-origin host with the data on another origin).

## Content-Security-Policy

If your site sets a CSP, the framed pages need:

- `script-src 'unsafe-inline'` (the pages carry their script inline)
- `style-src 'self' 'unsafe-inline'` (`'self'` for `skin.css`, the rest is inline)
- `font-src 'self'` (the web fonts in `fonts/`)
- `worker-src blob:` (fair-lines only; the other toys use no workers)
- `img-src data:` (fair-lines national size overlay is a data URI)
- `connect-src 'self'` plus `https://cdn.jsdelivr.net` if you use the CDN base
- landing page (`site/index.html`) only: `img-src 'self'` for its pictures and, optional, `style-src https://fonts.googleapis.com` with `font-src https://fonts.gstatic.com` for its web fonts; without them it falls back to system fonts. The four toys make no request to another host unless you point the data base at one. There is no analytics or tracking.
- `frame-src` / `child-src` on the host page allowing the origin that serves the toys; the toys set no `X-Frame-Options` or `frame-ancestors`, so do not add one on the server that hosts them.

## Notes

- Sizes: `site/` is 65.0 MB, of which `site/data/` is 61.8 MB. Toy pages are 0.2 MB (fair-lines), 1.3 MB (draw, includes Pennsylvania), 0.1 MB (regions), 0.03 MB (mesh) and 0.02 MB (compare).
- Deep links: `fair-lines/#PA` opens a state (any of the 50 postal codes; an unknown code opens Pennsylvania); `draw/?state=OH` and `draw/?region=PA` load from the data base. Pennsylvania in `draw/` is embedded and needs no data fetch. `regions/#states=9&map=1` opens a map of nine states. `mesh/#PA&step=3` opens the last step for a state with two or more districts; `&blocks=100` and `&cross=1` choose another mesh. `compare/#PA&map=county` opens one state and one kind of map. There is no file for the District of Columbia, which has no voting House seat.
- After a change to `site/`, run `python scripts/verify_site.py`.
