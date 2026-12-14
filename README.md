# vnbdigital-client

[![PyPI](https://img.shields.io/pypi/v/vnbdigital-client)](https://pypi.org/project/vnbdigital-client/) [![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://pypi.org/project/vnbdigital-client/) [![Publish](https://github.com/the78mole/vnbdigital-client/actions/workflows/publish.yml/badge.svg)](https://github.com/the78mole/vnbdigital-client/actions/workflows/publish.yml)
[![GitHub issues](https://img.shields.io/github/issues/the78mole/vnbdigital-client)](https://github.com/the78mole/vnbdigital-client/issues) [![License: MIT](https://img.shields.io/badge/license-MIT-blue)](https://github.com/the78mole/vnbdigital-client/blob/main/LICENSE) [![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv) [![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

A Python client library and CLI tool for accessing vnbdigital.de grid operator (Verteilnetzbetreiber) data. This package abstracts the GraphQL API and provides a simple, intuitive interface for looking up operators by their BDEW code.

## Features

- Find the grid operator (Verteilnetzbetreiber, VNB) for a postcode, address or coordinate
- Filter by voltage level (Niederspannung, Mittelspannung, Hochspannung)
- Look up operator master data: address, contact, website, services, documents
- Service areas of operators and postcodes as GeoJSON polygons, or the raw map tiles ([docs/areas.md](https://github.com/the78mole/vnbdigital-client/blob/main/docs/areas.md))
- Unified search, the same as the search box on vnbdigital.de
- BDEW code lookup via [bdew-codes.de](https://bdew-codes.de) (company and market function codes)
- Python API with typed dataclasses (`Operator`, `Region`, `SearchResult`) and a `vnbdigital` CLI
- MCP server for AI assistants (`vnbdigital-mcp`, extra `mcp`) ([docs/mcp.md](https://github.com/the78mole/vnbdigital-client/blob/main/docs/mcp.md))
- No API key needed

## Documentation

| Document | Content |
|---|---|
| [docs/cli.md](https://github.com/the78mole/vnbdigital-client/blob/main/docs/cli.md) | Every CLI command and option, with real output |
| [docs/python-api.md](https://github.com/the78mole/vnbdigital-client/blob/main/docs/python-api.md) | Every class, method and function, with real output |
| [docs/areas.md](https://github.com/the78mole/vnbdigital-client/blob/main/docs/areas.md) | Service-area polygons as GeoJSON and raw vector tiles (`vnbdigital area`) |
| [docs/mcp.md](https://github.com/the78mole/vnbdigital-client/blob/main/docs/mcp.md) | MCP server for Claude, VS Code and other AI assistants: setup and tools |
| [docs/graphql-api.md](https://github.com/the78mole/vnbdigital-client/blob/main/docs/graphql-api.md) | The vnbdigital GraphQL fields and bdew-codes.de endpoints behind the client, and what geodata they return |

## Installation

For users there are two optional extras (the third, `dev`, is for working on
the package itself). **`geo`** adds `shapely` and `mapbox-vector-tile`, which
`vnbdigital area`, `get_operator_area()` and `get_postcode_areas()` need to turn
the map tiles into GeoJSON polygons. Everything else, including
`vnbdigital area --raw`, works without it. **`mcp`** adds the MCP SDK (and `geo`)
for the `vnbdigital-mcp` server, see [docs/mcp.md](https://github.com/the78mole/vnbdigital-client/blob/main/docs/mcp.md).

Keep the quotes around `"vnbdigital-client[geo]"`: shells like zsh would
otherwise read the square brackets as a file pattern.

### As a command-line tool

| Tool | Without polygons | With polygons (`geo`) |
|---|---|---|
| uv | `uv tool install vnbdigital-client` | `uv tool install "vnbdigital-client[geo]"` |
| pipx | `pipx install vnbdigital-client` | `pipx install "vnbdigital-client[geo]"` |
| uvx (run once, no install) | `uvx --from vnbdigital-client vnbdigital --help` | `uvx --from "vnbdigital-client[geo]" vnbdigital area 179` |

### Without installing (uvx)

`uvx` runs the CLI in a temporary environment. Name the extra in `--from`,
otherwise that environment has no polygon support:

```bash
uvx --from "vnbdigital-client[geo]" vnbdigital area 179 -a          # polygons, ASCII preview
uvx --from "vnbdigital-client[geo]" vnbdigital area 179 -o estw.geojson
uvx --from vnbdigital-client vnbdigital area 179                    # fails: geo missing
uvx --upgrade --from "vnbdigital-client[geo]" vnbdigital area 179 -a  # fetch the newest release
```

The quotes matter here too. uvx keeps environments with and without `geo`
apart, so adding the extra to `--from` is all it takes; nothing has to be
uninstalled first. uvx reuses a cached environment, so after a new release it
may still run the old one; `--upgrade` makes it resolve and install the newest
release again.

### As a library in your project

| Tool | Without polygons | With polygons (`geo`) |
|---|---|---|
| pip | `pip install vnbdigital-client` | `pip install "vnbdigital-client[geo]"` |
| uv | `uv add vnbdigital-client` | `uv add "vnbdigital-client[geo]"` |
| Poetry | `poetry add vnbdigital-client` | `poetry add "vnbdigital-client[geo]"` |
| `pyproject.toml` / `requirements.txt` | `vnbdigital-client` | `vnbdigital-client[geo]` |

### Adding `geo` to an existing installation

Run the install again with the extra:

```bash
uv tool install "vnbdigital-client[geo]"       # uv tool: updates the existing tool
pipx install --force "vnbdigital-client[geo]"  # pipx: --force is needed
pip install "vnbdigital-client[geo]"           # pip: adds the two packages
```

Without the extra, `vnbdigital area` stops with:

```text
Error: Polygon support needs the optional dependencies: pip install "vnbdigital-client[geo]"
```

Check that it is there, in the environment the package is installed in:

```bash
uv tool list --show-extras | grep vnbdigital                # uv tool: shows [extras: geo]
pipx runpip vnbdigital-client show shapely mapbox-vector-tile  # pipx
python -c "import shapely, mapbox_vector_tile; print('geo ok')"  # pip/uv project: run with that venv's python
```

### From source

```bash
git clone https://github.com/the78mole/vnbdigital-client.git
cd vnbdigital-client
uv run vnbdigital --help                 # uv creates the venv and installs dependencies
uv run --extra geo vnbdigital area 179   # with polygon support
uv sync --extra geo                      # or install the extra into .venv once
```

`uv sync --extra dev` (for development) already includes the `geo` packages.

## Quick start

All output below was recorded against the live services on 2026-12-04.

### CLI

Who runs the grid in postcode 91058?

```console
$ vnbdigital nsp 91058

============================================================
  Niederspannung · 91058
============================================================
  [179] ESTW - Erlanger Stadtwerke AG  [Mittelspannung, Niederspannung]  (Niederspannung)
```

Operator master data:

```console
$ vnbdigital operator 179

============================================================
  ESTW - Erlanger Stadtwerke AG
============================================================
  ID:       179
  Adresse:  Äußere Brucker Str. 33, 91052 Erlangen
  Telefon:  09131 / 8230
  Kontakt:  kundenservice@estw.de
  Website:  https://www.estw.de
  Regionen: Bayern
  BBox:     [10.91519122198381, 49.532714468930735, 11.05367485400273, 49.64562988740217]
```

Search and resolve the operators for each hit (shortened):

```console
$ vnbdigital search "Erlanger Stadtwerke" --details
  [VNB] ESTW - Erlanger Stadtwerke AG
    Niederspannung, Mittelspannung
    URL: /vnb/179

  [LOCATION] Erlanger Straße, 91085 Weisendorf
    Weisendorf, Bayern
    URL: /overview?coordinates=49.625157,10.829115&searchType=LOCATION
    Netzbetreiber: 1
      - [1068] Bayernwerk Netz GmbH
  ...
```

| Command | Purpose |
|---|---|
| `vnbdigital search TERM [-d] [-j]` | Unified search (postcodes, places, addresses, operators) |
| `vnbdigital operator ID [-j]` | Basic operator data |
| `vnbdigital details ID [-j]` | Full operator data incl. services and documents |
| `vnbdigital batch ID... [-j]` | Several operators at once |
| `vnbdigital coordinates "LAT,LON" [--voltage V] [--nap] [-j]` | Operators at a point |
| `vnbdigital nsp PLZ\|"LAT,LON" [-j]` | Low-voltage operator |
| `vnbdigital msp PLZ\|"LAT,LON" [-j]` | Medium-voltage operator |
| `vnbdigital area ID\|--postcode PLZ [--detail fine] [-o FILE] [--raw]` | Service area as GeoJSON, or raw vector tiles |
| `vnbdigital bdew CODE [-d] [-j]` | BDEW company (6–7 digits) or market function (13 digits) |

See [docs/cli.md](https://github.com/the78mole/vnbdigital-client/blob/main/docs/cli.md) for all options and more output.

### Python

```python
from vnbdigital_client import VNBDigitalClient

client = VNBDigitalClient()

# 1. Search: returns POSTCODE, LOCATION and VNB hits
hit = next(r for r in client.search("91058") if r.type == "POSTCODE")
print(hit.id, hit.title, hit.subtitle)
# soEbJkxB68ZM6Yvdt 91058 Erlangen

# 2. Operators for that postcode, per voltage level
for v in client.search_by_postcode(hit.id)["vnbs"]:
    print(v["_id"], v["name"], v["voltageTypes"])
# 179 ESTW - Erlanger Stadtwerke AG ['Niederspannung', 'Mittelspannung']

for v in client.search_by_postcode(hit.id, voltage_types=["Hochspannung"])["vnbs"]:
    print(v["_id"], v["name"], v["voltageTypes"])
# 1068 Bayernwerk Netz GmbH ['Hochspannung']

# 3. Operator details
op = client.get_operator_details("179")
print(op.name, op.website, op.types)
# ESTW - Erlanger Stadtwerke AG https://www.estw.de ['Mittelspannung', 'Niederspannung']

# 4. Operators at a coordinate ("lat,lon")
res = client.search_by_coordinates("49.5510,11.1101", voltage_types=["Hochspannung"])
print([v["name"] for v in res["vnbs"]])
# ['N-ERGIE Netz GmbH']
```

```python
from vnbdigital_client import lookup_bdew_by_market_code

print(lookup_bdew_by_market_code("9903445000000")["name"])
# A&A Stromallianz GmbH
```

See [docs/python-api.md](https://github.com/the78mole/vnbdigital-client/blob/main/docs/python-api.md) for every method, the return
shapes and the error behaviour.

### Service areas as polygons

The API itself only returns a bounding box. `vnbdigital area` builds the real
outline from the map tiles and writes GeoJSON (needs the `geo` extra):

```bash
pip install "vnbdigital-client[geo]"
vnbdigital area 179 --detail fine -o estw.geojson
vnbdigital area --postcode 91058 | jq '.features[0].properties'
vnbdigital area 179 --raw -o tiles/      # undecoded vector tiles
```

![ESTW grid area and PLZ 91058 as polygons](https://raw.githubusercontent.com/the78mole/vnbdigital-client/main/docs/images/area-estw-179.png)

See [docs/areas.md](https://github.com/the78mole/vnbdigital-client/blob/main/docs/areas.md).

### Good to know

- The GraphQL API returns **no service-area polygons**, only a bounding box
  (`bbox`, `[west, south, east, north]`) and a map-tile URL (`layerUrl`). The
  `geometry` of a coordinate lookup is only the point you asked for. Use
  `vnbdigital area` for polygons.
- The default voltage filter is low + medium voltage. Some points (e.g.
  49.5510,11.1101) return no operator with it, but do with `Hochspannung`.

## Development

### Using Dev Container

This project includes a dev container configuration for easy development:

1. Open the project in VS Code
2. Install the "Dev Containers" extension
3. Click "Reopen in Container" when prompted
4. The workspace is mounted into the container automatically
5. When you run the first `uv` command, it will create a `.venv` and install dependencies

### Manual Setup

```bash
# Install uv
curl -LsSf https://astral.sh/uv/install.sh | sh

# Run tests (uv automatically creates a .venv and installs all dependencies)
uv run --extra dev pytest

# Run linting
uv run --extra dev ruff check src/

# Format code
uv run --extra dev black src/

# Type checking
uv run --extra dev mypy src/vnbdigital_client/
```

### Running Tests

```bash
# Run all tests
uv run --extra dev pytest

# Run with coverage
uv run --extra dev pytest --cov=vnbdigital_client --cov-report=html

# Run specific test file
uv run --extra dev pytest tests/test_client.py
```

## Project Structure

```
vnbdigital-client/
├── .devcontainer/          # Dev container configuration
├── .github/workflows/
│   └── publish.yml         # Tests, version bump and PyPI publishing
├── docs/                   # CLI, Python API, polygons and underlying API reference
├── examples/               # Runnable example scripts
├── scripts/                # Maintenance scripts
├── src/vnbdigital_client/
│   ├── __init__.py
│   ├── client.py           # API client and BDEW lookups
│   ├── geo.py              # Service-area polygons from the map tiles
│   ├── cli.py              # CLI tool
│   └── mcp_server/         # MCP server (extra "mcp", command vnbdigital-mcp)
├── tests/
│   ├── test_client.py
│   ├── test_cli.py
│   ├── test_geo.py
│   └── test_mcp_*.py       # MCP server (skipped without the mcp extra)
├── pyproject.toml
└── README.md
```

## Configuration

### Environment Variables

- `VNBDIGITAL_API_URL`: GraphQL endpoint URL (default: https://www.vnbdigital.de/gateway/graphql). Used by the CLI and by `VNBDigitalClient()` when no `api_url` is passed.
- `BDEW_LOOKUP_URL`: Base URL for bdew-codes.de lookups (default: https://bdew-codes.de)

### Renovate

This project uses Renovate for automated dependency updates. Configuration is in `renovate.json`.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add some amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the [LICENSE](https://github.com/the78mole/vnbdigital-client/blob/main/LICENSE) file for details.

## Author

Daniel Glaser

## Acknowledgments

- Built with [uv](https://github.com/astral-sh/uv) - A fast Python package installer
- CLI built with [Click](https://click.palletsprojects.com/)
- Data provided by [vnbdigital.de](https://www.vnbdigital.de)
