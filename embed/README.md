# Embedding the toys in your own site

The toys are static pages under `site/`. They need no build step, no server code and no GitHub Pages. Machine-readable details are in [`manifest.json`](manifest.json).

```
site/
  index.html            optional landing page
  play/                 whole-US playground: index.html, engine.js, view.js, worker.js (data in data/play/)
  state/index.html      one state, many maps          (two files per state opened; one more, and a Blob Web Worker,
                                                     when a visitor runs something. Needs fair-lines/ next to it)
  regions/index.html    the whole US                  (two data files, 0.4 MB; a third, 0.02 MB,
                                                     when a visitor opens the votes)
  draw/index.html       draw your own districts
  fair-lines/index.html the full state solver         (uses a Blob Web Worker)
  skin.css, fonts/      shared colours and web fonts, loaded by the toys as ../skin.css
  data/                 shared JSON, 68.9 MB: <ST>.json x50, graphs/<ST>.json and shapes/<ST>.json (real borders),
                        national.json, national_borders.json, national_counties.json, us.json, us_sizefn.json,
                        borderless.json, borderless_votes.json and us_districts.json (regions), cities.json, layers/<ST>.json, regions/<ST>.json (draw),
                        maps/numbers.json, maps/<ST>.json x44 and mesh/<ST>.json x44 (state).
                        No page reads borderless_plan.json: it is there for recounts.
  img/                  landing thumbnails and screenshots
```

Every URL inside `site/` is relative (no leading slash), so the folder works under any mount path such as `/projects/imaginary-maps/`. `scripts/verify_site.py` tests exactly that.

## The one data setting

All fetches go through one base URL, resolved in this order:

1. `window.REDISTRICTING_DATA_BASE`, set by a script in the toy page that runs before the toy's own script
2. default `../data/`, relative to the toy page, i.e. `site/data/`

The URL of a toy cannot change this setting. Earlier versions read a `?data-base=<url>` query parameter; it was removed, because any link could then make the toy load data from a foreign host on your site.

A trailing slash is added if missing. An absolute base must send CORS headers (`Access-Control-Allow-Origin: *`); jsDelivr and most object stores do.

## Recipe (a): copy `site/` into your static dir

Copy the whole folder, keeping `data/`, `skin.css` and `fonts/` next to the toy folders.

```
cp -r site  <your-site>/public/projects/imaginary-maps      # Astro/Next public/, Hugo static/, Eleventy passthrough, ...
```

Then link or iframe each toy:

```html
<a href="/projects/imaginary-maps/play/">The whole US playground</a>
<a href="/projects/imaginary-maps/state/">One state, many maps</a>
<a href="/projects/imaginary-maps/regions/">The whole US</a>
<a href="/projects/imaginary-maps/draw/">Draw your own</a>
<a href="/projects/imaginary-maps/fair-lines/">State solver</a>
```

```html
<iframe src="/projects/imaginary-maps/play/" title="The whole US playground"
        width="100%" style="aspect-ratio:4/3; min-height:720px; border:0" loading="lazy"
        sandbox="allow-scripts allow-same-origin allow-downloads" allow="clipboard-write" referrerpolicy="no-referrer"></iframe>

<iframe src="/projects/imaginary-maps/fair-lines/#PA" title="State solver: districts with equal people"
        width="100%" style="aspect-ratio:4/3; min-height:640px; border:0" loading="lazy"
        sandbox="allow-scripts allow-same-origin allow-downloads" allow="clipboard-write" referrerpolicy="no-referrer"></iframe>

<iframe src="/projects/imaginary-maps/draw/" title="Draw your own districts"
        width="100%" style="aspect-ratio:4/3; min-height:720px; border:0" loading="lazy"
        sandbox="allow-scripts allow-same-origin" referrerpolicy="no-referrer"></iframe>

<iframe src="/projects/imaginary-maps/regions/" title="The whole US"
        width="100%" style="aspect-ratio:4/3; min-height:640px; border:0" loading="lazy"
        sandbox="allow-scripts allow-same-origin allow-downloads" allow="clipboard-write" referrerpolicy="no-referrer"></iframe>

<iframe src="/projects/imaginary-maps/state/" title="One state, many maps"
        width="100%" style="aspect-ratio:4/3; min-height:640px; border:0" loading="lazy"
        sandbox="allow-scripts allow-same-origin" referrerpolicy="no-referrer"></iframe>
```

If your generator rewrites or hashes static files, exclude this folder from processing; the pages are single-file and contain inline script and style that must stay intact.

## Recipe (b): iframe the pages, data from jsDelivr

Host the pages yourself but leave out the 68.9 MB of data: `rsync -a --exclude data site/ <dest>/`. (The pages cannot be iframed from jsDelivr itself, which serves HTML as plain text.) Point the toys at jsDelivr with one line in the `index.html` of `play/`, `state/`, `regions/`, `draw/` and `fair-lines/`, right after `<meta charset="utf-8">`:

```html
<script>window.REDISTRICTING_DATA_BASE = "https://cdn.jsdelivr.net/gh/domattioli/ImaginaryMaps@COMMIT_OR_TAG/site/data/";</script>
```

Then iframe your copies:

```html
<iframe src="/projects/imaginary-maps/fair-lines/#PA"
        title="State solver" width="100%" style="aspect-ratio:4/3; min-height:640px; border:0" loading="lazy"
        sandbox="allow-scripts allow-same-origin allow-downloads" allow="clipboard-write" referrerpolicy="no-referrer"></iframe>

<iframe src="/projects/imaginary-maps/draw/?state=OH"
        title="Draw your own districts" width="100%" style="aspect-ratio:4/3; min-height:720px; border:0" loading="lazy"
        sandbox="allow-scripts allow-same-origin" referrerpolicy="no-referrer"></iframe>
```

Replace `COMMIT_OR_TAG` with a full commit hash or a tag. Do not use a branch name in production: jsDelivr caches branch URLs for up to 12 hours. Check a pin with `curl -I https://cdn.jsdelivr.net/gh/domattioli/ImaginaryMaps@COMMIT_OR_TAG/site/data/us.json` (expect 200 and `access-control-allow-origin: *`). The largest file, `national.json`, is 9.3 MB; jsDelivr's documented per-file limit for GitHub is 20 MB.

Status: the jsDelivr URL was not reachable from the environment this repo was prepared in (outbound proxy returned 403), so the CDN path was only exercised against a CORS-enabled local server standing in for the CDN. The repository is public, which jsDelivr requires.

## Recipe (c): link out

If you serve nothing, link to the repository and let visitors run it locally (`python -m http.server -d site 8000`):

```html
<a href="https://github.com/domattioli/ImaginaryMaps#run-locally">Imaginary Maps (source and run instructions)</a>
```

## Iframe attributes: why these

- `sandbox="allow-scripts allow-same-origin"`: scripts are required; same-origin is required so the page can fetch its data from your origin and so the Blob Web Workers (state, fair-lines) start. The state solver and The whole US also offer their map as a picture to save, which needs `allow-downloads`. The toys open no popups, forms or top-level navigation, so none of those sandbox tokens are needed. In `localStorage` they keep the key `theme` (`light` or `dark`), so a site on the same origin can set the starting theme; the state solver also keeps the visitor's last maps and settings (keys that start with `fairlines.`). Nothing is sent anywhere. Note that scripts plus same-origin on a same-origin page lets the framed page remove its own sandbox, so the sandbox only protects when the toys are hosted on a different origin than your site (recipe b with the pages on a separate subdomain).
- `allow="clipboard-write"`: the "Copy link" button of the state solver and of The whole US needs it when the toy is on another origin. No other Permissions-Policy feature (camera, geolocation, fullscreen, ...) is used.
- `referrerpolicy="no-referrer"`: nothing needs the referrer.
- Height: use `min-height` as above; the pages are fixed-layout dashboards, not auto-sizing, so there is no `postMessage` resize protocol.
- Both recipes above are exercised by `scripts/verify_site.py` (same-origin host, and a cross-origin host with the data on another origin).

## Content-Security-Policy

If your site sets a CSP, the framed pages need:

- `script-src 'unsafe-inline'` (the pages carry their script inline)
- `style-src 'self' 'unsafe-inline'` (`'self'` for `skin.css`, the rest is inline)
- `font-src 'self'` (the web fonts in `fonts/`)
- `worker-src blob:` (state and fair-lines only; the other toys use no workers)
- `img-src data:` (fair-lines national size overlay is a data URI)
- `connect-src 'self'` plus `https://cdn.jsdelivr.net` if you use the CDN base
- `play/` only: `script-src 'self'` (for `engine.js` and `view.js`) and `worker-src 'self'` (for `worker.js`)
- landing page (`site/index.html`) only: `img-src 'self'` for its two pictures. No page makes a request to another host unless you point the data base at one. There is no analytics or tracking.
- `frame-src` / `child-src` on the host page allowing the origin that serves the toys; the toys set no `X-Frame-Options` or `frame-ancestors`, so do not add one on the server that hosts them.

## Notes

- Sizes: `site/` is 71.8 MB, of which `site/data/` is 68.9 MB. Toy pages are 0.05 MB (state), 0.1 MB (regions), 1.3 MB (draw, includes Pennsylvania) and 0.2 MB (fair-lines).
- Deep links: `fair-lines/#PA` opens a state (any of the 50 postal codes; an unknown code opens Pennsylvania); `draw/?state=OH` and `draw/?region=PA` load from the data base. Pennsylvania in `draw/` is embedded and needs no data fetch. `regions/#states=9&map=1` opens a map of nine states. `regions/#view=solver` opens new districts in today's states, `regions/#view=across` districts that may cross state lines, and `regions/#view=none` the same districts without states. `state/#PA&map=county` opens one state and one kind of map; `&view=all` and `&view=agree` choose the view, and `&map=mix&mix=solver.county` combines two maps. There is no file for the District of Columbia, which has no voting House seat.
- After a change to `site/`, run `python scripts/verify_site.py`.
