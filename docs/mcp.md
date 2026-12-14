# MCP server

`vnbdigital-client` ships a [Model Context Protocol](https://modelcontextprotocol.io)
server, so AI assistants such as Claude Desktop, Claude Code or VS Code Copilot can
look up grid operators, service areas and BDEW codes directly. It lives in
`vnbdigital_client.mcp_server`, needs the optional extra **`mcp`** and starts with
the `vnbdigital-mcp` command (stdio transport).

The server used to be the separate package
[vnbdigital-mcp](https://github.com/the78mole/vnbdigital-mcp); its tools are
unchanged, plus the service-area tools below.

## Installation

The `mcp` extra pulls in the MCP SDK and the `geo` dependencies (for the polygon tools).
Keep the quotes, zsh would otherwise read the brackets as a file pattern.

| Tool | Command |
|---|---|
| uvx (run once, no install) | `uvx --from "vnbdigital-client[mcp]" vnbdigital-mcp` |
| uv | `uv tool install "vnbdigital-client[mcp]"` |
| pipx | `pipx install "vnbdigital-client[mcp]"` |
| pip | `pip install "vnbdigital-client[mcp]"` |

Without the extra, `vnbdigital-mcp` exits with a hint on how to install it.

## Configuration

### VS Code (`.vscode/mcp.json`)

```json
{
  "servers": {
    "vnbdigital": {
      "command": "bash",
      "args": ["-l", "-c", "uvx --from 'vnbdigital-client[mcp]' vnbdigital-mcp"]
    }
  }
}
```

`bash -l` loads the login profile so `uvx` is found in `~/.local/bin`.

### Claude Desktop (`claude_desktop_config.json`)

```json
{
  "mcpServers": {
    "vnbdigital": {
      "command": "uvx",
      "args": ["--from", "vnbdigital-client[mcp]", "vnbdigital-mcp"]
    }
  }
}
```

### Claude Code

```bash
claude mcp add vnbdigital -- uvx --from "vnbdigital-client[mcp]" vnbdigital-mcp
```

### Local checkout

```bash
uv run --extra mcp vnbdigital-mcp
npx @modelcontextprotocol/inspector uv run --extra mcp vnbdigital-mcp   # MCP Inspector
```

## Tools

### vnbdigital.de

| Tool | Description |
|---|---|
| `get_operator` | Master data of an operator by vnbdigital ID |
| `get_operator_details` | Full details including services, documents and logo |
| `get_operators` | Batch lookup for up to 50 IDs in one call |
| `search` | Free-text search (postcode, name, city, region), like the vnbdigital.de search box |
| `search_by_coordinates` | Responsible operators for a `"lat,lon"` coordinate |
| `search_by_postcode` | Responsible operators for a 5-digit postcode, optionally filtered by voltage |
| `get_nsp_operator` | Low-voltage (Niederspannung) operator for a postcode or `"lat,lon"` |
| `get_msp_operator` | Medium-voltage (Mittelspannung) operator for a postcode or `"lat,lon"` |
| `get_operator_area` | Service area of an operator as a GeoJSON `Feature` (`voltage`: `Niederspannung`, `Mittelspannung`, `Hochspannung` or `all`; `detail`: `coarse` or `fine`) |
| `get_postcode_area` | Area of a postcode as a GeoJSON `FeatureCollection` (`detail`: `coarse` or `fine`) |

The area tools build the polygons from the vnbdigital.de map tiles, the same way as
`vnbdigital area` ([areas.md](areas.md)). That takes a few seconds per call, and
`detail="fine"` noticeably longer; the GeoJSON can be large for big operators.

### BDEW register (bdew-codes.de)

| Tool | Description |
|---|---|
| `bdew_lookup_by_company_code` | Company by its 6–7 digit BDEW CompanyUId |
| `bdew_lookup_by_market_code` | Company by a 13-digit BDEW market function code |
| `bdew_get_market_function_detail` | Address and contact of a market function entry |

Company names in the BDEW register do not always match those on vnbdigital.de.

Errors (unknown ID, network problems, invalid arguments) come back as
`{"error": "..."}` instead of failing the tool call, also for tools that
otherwise return a list.

Postcode tools only use search hits whose code equals the given postcode; if a
code has several areas, their operators are merged.

Text in the results (operator names, descriptions, services, documents, BDEW
entries) comes from vnbdigital.de and bdew-codes.de, not from this server. The
server tells the assistant to treat it as data, and clients should do the same.

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `VNBDIGITAL_API_URL` | `https://www.vnbdigital.de/gateway/graphql` | GraphQL endpoint |
| `VNBDIGITAL_TIMEOUT` | `30` | HTTP timeout in seconds (invalid values fall back to 30 with a warning on stderr) |
| `BDEW_LOOKUP_URL` | `https://bdew-codes.de` | Base URL for BDEW lookups |

## Example prompts

- "Wer ist der Netzbetreiber für Niederspannung in 91058?" → `get_nsp_operator("91058")`
- "Zeig mir das Netzgebiet der ESTW (ID 179) als GeoJSON." → `get_operator_area("179")`
- "Welche Firma steckt hinter dem BDEW-Code 9903445000000?" → `bdew_lookup_by_market_code("9903445000000")`
