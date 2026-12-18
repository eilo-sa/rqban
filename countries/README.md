# Countries (one folder, one track each)

Each country is fully separate: `countries/<slug>/` holds its page (`index.html`), registry (`country.json`), scripts (`scripts/`),
and build tools. On the server it runs in its own work dir (`WORK/<slug>`) and publishes only to `WWW/<slug>/` (page + `data/*.json`).
Countries share nothing but the generic helpers in `scripts/` (news policy, Telegram parser) and the dashboard.

- **Yemen** is the original and still runs from the legacy root paths (`scripts/`, `WORK`). It is moved last, deliberately.
- **A new country** = a folder with `country.json` (lanes + feed names) + scripts + page. It stays OFF until
  `server/control.json` → `feeds["country.<slug>"]` is `true`. Per-script switches: `feeds["<slug>.<feed>"]`.
- Planned: lebanon (this branch), then iraq, iran, occupied palestine.
- Sudan (18 Dec 2026): army = legitimate government, RSF = militia, with zones. Rebuild: `build/build_geo.py <NE dir>`, `build/build_page_geo.py <NE dir>`, `build/make_page.py`. Zones: put the owner's reference map in `build/zones_sd.json` ({"rsf": GeoJSON geometry, "src": "..."}) and rebuild.
- Lebanon: `python3 countries/lebanon/scripts/test_events.py` after any geocoder/filter change; `build/` regenerates the map data/page.
