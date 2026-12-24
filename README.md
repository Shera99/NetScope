# NetScope

NetScope shows how internet traffic gets from A to B on an interactive globe. It reconstructs the path between two networks from public BGP data and tells you where each part of the answer comes from and how far to trust it.

> **Status:** work in progress. Everything runs locally in Docker; there is no public instance yet.

## Features

- **Route A → B.** Enter an IP, a prefix or an ASN and get the observed AS path, with a confidence level and its sources.
- **Compare** up to 8 routes: shared networks, path differences, lower bound for RTT.
- **Cards** for networks, prefixes, IP addresses and submarine cables.
- **Search** by AS number or name, IP, prefix, city or cable.
- **Map layers:** 270 submarine cable systems, cities, and data centers from OpenStreetMap. Globe and 2D views, English and Russian UI.

The IXP layer is implemented but has no data yet: it needs permission from each exchange.

## How routes are built

Paths come from RIB dumps of 11 RIPE RIS and RouteViews collectors. Most networks do not feed a collector directly, so NetScope falls back step by step and always labels the level it used:

| Level | What you see |
|---|---|
| S0 | The path of A itself: A peers with a collector |
| S1 | A appears inside observed paths; the part from A to B is shown |
| S2 | A is a stub network; paths of its likely upstreams are shown |
| S3 | Paths seen from other networks in A's country |
| S4 | Only the common tail of all paths to B |

A BGP path is a logical route between networks. It is not a traceroute, and it says nothing about which physical cables carry the traffic. Lines on the map are schematic.

## Quick start

You need Docker with Compose, `make`, about 8 GB of memory for Docker and 30 GB of free disk space.

```bash
make build         # images: backend, PostgreSQL 18 + PostGIS, frontend
make sync          # Python dependencies
make web-install   # frontend dependencies
make migrate       # database schema
```

Load the data. This downloads a little over 2 GB, and the BGP steps take tens of minutes:

```bash
netscope() { docker compose run --rm backend uv run --frozen netscope "$@"; }

netscope ingest reference         # AS names, IP geolocation
netscope ingest geonames          # countries and cities
netscope ingest cables            # submarine cables (bundled with the code)
netscope ingest imagery           # satellite image for the globe
netscope ingest select-sessions   # download RIB dumps, choose BGP sessions
netscope ingest build-topology    # AS adjacency
netscope ingest build-rib         # BGP table used for routes
make tiles                        # base map and map layers
```

Start the app:

```bash
make web
```

Then open http://127.0.0.1:5173/?a=80.81.192.1&b=133.242.0.1.

Optional: `netscope ingest osm-telecom` followed by `netscope tiles publish` adds data centers, and `make worker` keeps the data up to date on a schedule. Ports and other settings are listed in [.env.example](.env.example); the defaults work without a `.env` file.

## API

The API runs at http://127.0.0.1:8000, with Swagger UI at `/v1/docs` and the OpenAPI schema at `/v1/openapi.json`.

```bash
curl 'http://127.0.0.1:8000/v1/routes?a=AS6939&b=8.8.8.8'
```

| Endpoint | Returns |
|---|---|
| `GET /v1/routes?a=&b=` | Paths from A to B |
| `GET /v1/routes/{route_id}` | One path by its ID |
| `GET`, `POST /v1/routes/compare` | Comparison of 2–8 routes |
| `GET /v1/search?q=` | Networks, addresses, cities and cables |
| `GET /v1/asns/{asn}`, `…/neighbors`, `…/prefixes` | Network card, its neighbors and prefixes |
| `GET /v1/prefixes/{network}/{length}`, `GET /v1/ips/{ip}` | Prefix and IP cards |
| `GET /v1/cables/{cable_id}` | Submarine cable card |
| `GET /v1/sources`, `GET /v1/sources/{source_id}` | Data sources, licenses and freshness |
| `GET /v1/map/layers` | Map tile manifest |

Responses use a `{data, meta, links}` envelope; errors follow RFC 9457.

## Stack

- **Backend:** Python 3.14, FastAPI, psycopg 3, procrastinate, bgpkit-parser
- **Database:** PostgreSQL 18, PostGIS
- **Frontend:** React 19, TypeScript, Vite, MapLibre GL JS
- **Tiles:** Tippecanoe, PMTiles

```text
backend/   Python package, migrations, tests
web/       single-page app
docker/    images and nginx configuration
scripts/   server setup, deployment, checks
docs/      architecture and runbooks
```

## Development

```bash
make check       # backend: ruff, mypy, import-linter, pytest
make web-check   # frontend: ESLint, tsc, Vitest, bundle budgets
make ci          # all of the above, plus diagrams and a secret scan
make help        # every command
```

The [architecture docs](docs/architecture/README.md), [runbooks](docs/runbooks/) and code comments are in Russian.

## Data sources

| Source | Used for | Terms |
|---|---|---|
| [RIPE NCC RIS](https://www.ripe.net/ris) | BGP paths | RIPE NCC terms, attribution required |
| [RouteViews](https://www.routeviews.org) | BGP paths | CC BY 4.0 |
| [iptoasn.com](https://iptoasn.com) | AS names | PDDL 1.0 |
| [DB-IP Lite](https://db-ip.com) | IP geolocation | CC BY 4.0 |
| [GeoNames](https://www.geonames.org) | Countries, cities, cable landing points | CC BY 4.0 |
| [OpenStreetMap](https://www.openstreetmap.org/copyright), [Protomaps](https://protomaps.com) | Base map, data centers | ODbL 1.0 |
| [Natural Earth](https://www.naturalearthdata.com) | Drawing cable lines around land | Public domain |
| [NASA Blue Marble](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/) | Globe imagery | NASA media guidelines |

Submarine cable facts are compiled by hand from public sources, which are linked on every cable card.

## License

Copyright © 2026 Shera99. The code is licensed under the [GNU AGPL v3.0](LICENSE) (`AGPL-3.0-only`): if you run a modified version as a network service, you must offer its source code to your users.

Bundled third-party files keep their own terms: [Noto Sans glyphs](web/public/fonts/README.md) (OFL 1.1), the [procrastinate schema](backend/migrations/sql/procrastinate-LICENSE.txt) (MIT) and the [RouteViews logo](web/public/logos/README.md). Data remains under the terms of its sources.
