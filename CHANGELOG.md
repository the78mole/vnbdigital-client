# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- MCP server, formerly the separate package `vnbdigital-mcp`: optional extra `mcp`,
  command `vnbdigital-mcp` (module `vnbdigital_client.mcp_server`). All previous tools,
  plus `get_operator_area` and `get_postcode_area` for service areas as GeoJSON.
  See `docs/mcp.md`.
- `vnbdigital area -a/--ascii` shows the area as rough ASCII art on the console
  (`-w/--width` sets the width); `vnbdigital_client.geo.ascii_map()` renders it.
- `vnbdigital area`: service area of an operator (`OPERATOR_ID`, `--voltage`) or postcode
  (`--postcode`) as GeoJSON, to stdout or `-o FILE`; `--detail fine` refines the border
  with zoom-14 tiles; `--raw` writes the undecoded vector tiles (directory or tar stream),
  `--tile Z/X/Y` a single tile.
- `VNBDigitalClient.get_operator_area()`, `get_postcode_areas()` and the
  `vnbdigital_client.geo` module; optional extra `geo` (shapely, mapbox-vector-tile).

### Documentation
- New `docs/` reference (CLI, Python API, polygons, underlying GraphQL / bdew-codes.de endpoints)
  with output recorded from the live services.
- README rewritten with a quick start based on real queries; project structure corrected.

### Fixed
- `search_postcode()` works again: vnbdigital.de removed `vnb_postcodes`, so it now
  combines `vnb_search` and `vnb_postcode`.
- `vnbdigital details` shows the service type name for services without a title
  instead of `None`.
- `VNBDigitalClient()` reads `VNBDIGITAL_API_URL` when no `api_url` is passed.
- `vnbdigital bdew` rejects numeric codes that are not 6–7 or 13 digits with exit code 2.
- The client raises `RuntimeError` for non-JSON responses and responses without a
  `data` object instead of returning empty results.
- `get_operator()` / `get_operator_details()` failed with GraphQL validation errors because
  `vnb_vnb` now returns the `vnb_Entity` interface; the queries now select fields via
  `... on vnb_VNB`.

## [0.1.0] - 2026-02-08

### Added
- Initial release of vnbdigital-client
- Python client library for accessing vnbdigital.de database
- GraphQL abstraction layer with simple API methods:
  - `search()` - Search for items
  - `get_item()` - Get specific item by ID
  - `list_collections()` - List all collections
  - `get_collection()` - Get items from a collection
- Command-line interface (CLI) with Click:
  - `vnbdigital search` - Search for items
  - `vnbdigital get` - Get specific item
  - `vnbdigital collections` - List collections
  - `vnbdigital collection` - Get collection items
  - Support for JSON and table output formats
- Project setup with uv package manager
- pyproject.toml configuration
- Renovate configuration for automated dependency updates
- GitHub Actions workflows:
  - CI workflow for testing and linting
  - PyPI publish workflow for releases
- Dev container support with:
  - Dockerfile with Python 3.12 and uv
  - VS Code devcontainer.json configuration
- Comprehensive test suite with pytest (67% coverage)
- Documentation:
  - Detailed README with usage examples
  - Contributing guidelines
  - Example scripts
- Code quality tools:
  - Black for code formatting
  - Ruff for linting
  - mypy for type checking

### Security
- Added explicit permissions to GitHub Actions workflows
- Passed CodeQL security scanning with no alerts

[0.1.0]: https://github.com/the78mole/vnbdigital-client/releases/tag/v0.1.0
