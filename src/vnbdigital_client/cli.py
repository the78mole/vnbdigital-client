"""
Command-line interface for vnbdigital-client.

This module provides a CLI tool for looking up grid operators on vnbdigital.de
from the command line.
"""

import io
import json
import math
import os
import shutil
import sys
import tarfile
import time
import unicodedata
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple, cast
from urllib.parse import parse_qs, urlparse

import click

from vnbdigital_client import VNBDigitalClient
from vnbdigital_client.client import (
    lookup_bdew_by_company_code,
    lookup_bdew_by_market_code,
    lookup_bdew_market_function_detail,
)


@click.group()
@click.option("--api-url", envvar="VNBDIGITAL_API_URL", help="GraphQL endpoint URL")
@click.pass_context
def main(ctx: click.Context, api_url: Optional[str]) -> None:
    """
    vnbdigital CLI - Look up grid operators on vnbdigital.de.

    Operators are identified by their BDEW code or vnbdigital ID.

    \b
    Environment variables:
      VNBDIGITAL_API_URL   Override the vnbdigital.de GraphQL endpoint
      BDEW_LOOKUP_URL      Override the bdew-codes.de base URL (used by: bdew)
    """
    ctx.ensure_object(dict)
    ctx.obj["client"] = VNBDigitalClient(api_url=api_url)


@main.command()
@click.argument("operator_id")
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["json", "table"]),
    default="table",
    help="Output format: 'table' (default) or 'json'.",
)
@click.option(
    "--json", "-j", "json_flag", is_flag=True, help="JSON output (shorthand for --format json)."
)
@click.pass_context
def operator(ctx: click.Context, operator_id: str, output_format: str, json_flag: bool) -> None:
    """
    Get basic information for a grid operator.

    OPERATOR_ID is the BDEW code or vnbdigital ID (e.g. "179").

    \b
    Options:
      --format [json|table]  Output format (default: table)
      -j, --json             JSON output (shorthand for --format json)

    Examples:

    \b
        vnbdigital operator 179
        vnbdigital operator 179 -j
    """
    client: VNBDigitalClient = ctx.obj["client"]
    if json_flag:
        output_format = "json"

    try:
        op = client.get_operator(operator_id)

        if op is None:
            click.echo(f"Operator '{operator_id}' not found.")
            sys.exit(1)

        if output_format == "json":
            click.echo(json.dumps(op.raw, indent=2, ensure_ascii=False))
        else:
            click.echo(f"\n{'=' * 60}")
            click.echo(f"  {op.name}")
            click.echo(f"{'=' * 60}")
            click.echo(f"  ID:       {op.id}")
            if op.address or op.postcode or op.city:
                click.echo(f"  Adresse:  {op.address}, {op.postcode} {op.city}")
            if op.phone:
                click.echo(f"  Telefon:  {op.phone}")
            if op.contact:
                click.echo(f"  Kontakt:  {op.contact}")
            if op.website:
                click.echo(f"  Website:  {op.website}")
            if op.regions:
                names = ", ".join(r.name for r in op.regions)
                click.echo(f"  Regionen: {names}")
            if op.bbox:
                click.echo(f"  BBox:     {op.bbox}")
            click.echo()
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@main.command()
@click.argument("operator_id")
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["json", "table"]),
    default="table",
    help="Output format: 'table' (default) or 'json'.",
)
@click.option(
    "--json", "-j", "json_flag", is_flag=True, help="JSON output (shorthand for --format json)."
)
@click.pass_context
def details(ctx: click.Context, operator_id: str, output_format: str, json_flag: bool) -> None:
    """
    Get detailed information for a grid operator.

    Returns additional fields like description, types, logo, services, etc.

    \b
    Options:
      --format [json|table]  Output format (default: table)
      -j, --json             JSON output (shorthand for --format json)

    Examples:

    \b
        vnbdigital details 179
        vnbdigital details 179 -j
    """
    client: VNBDigitalClient = ctx.obj["client"]
    if json_flag:
        output_format = "json"

    try:
        op = client.get_operator_details(operator_id)

        if op is None:
            click.echo(f"Operator '{operator_id}' not found.")
            sys.exit(1)

        if output_format == "json":
            click.echo(json.dumps(op.raw, indent=2, ensure_ascii=False))
        else:
            click.echo(f"\n{'=' * 60}")
            click.echo(f"  {op.name}")
            click.echo(f"{'=' * 60}")
            click.echo(f"  ID:          {op.id}")
            if op.types:
                click.echo(f"  Typ:         {', '.join(op.types)}")
            if op.description:
                click.echo(f"  Beschreibung: {op.description}")
            if op.address or op.postcode or op.city:
                click.echo(f"  Adresse:     {op.address}, {op.postcode} {op.city}")
            if op.phone:
                click.echo(f"  Telefon:     {op.phone}")
            if op.contact:
                click.echo(f"  Kontakt:     {op.contact}")
            if op.website:
                click.echo(f"  Website:     {op.website}")
            if op.image_url:
                click.echo(f"  Bild:        {op.image_url}")
            if op.logo_url:
                click.echo(f"  Logo:        {op.logo_url}")
            if op.regions:
                names = ", ".join(r.name for r in op.regions)
                click.echo(f"  Regionen:    {names}")
            if op.bbox:
                click.echo(f"  BBox:        {op.bbox}")
            if op.clicks is not None:
                click.echo(f"  Aufrufe:     {op.clicks}")
            # Services
            services = op.raw.get("services", [])
            if services:
                click.echo(f"\n  Dienste ({len(services)}):")
                for svc in services:
                    title = svc.get("title") or (svc.get("type") or {}).get("name") or "N/A"
                    click.echo(f"    - {title}")
            # Documents
            documents = op.raw.get("documents", [])
            if documents:
                click.echo(f"\n  Dokumente ({len(documents)}):")
                for doc in documents:
                    click.echo(f"    - {doc.get('name', 'N/A')} ({doc.get('type', '')})")
            click.echo()
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@main.command(name="batch")
@click.argument("operator_ids", nargs=-1, required=True)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["json", "table"]),
    default="table",
    help="Output format: 'table' (default) or 'json'.",
)
@click.option(
    "--json", "-j", "json_flag", is_flag=True, help="JSON output (shorthand for --format json)."
)
@click.pass_context
def batch_lookup(
    ctx: click.Context, operator_ids: tuple, output_format: str, json_flag: bool
) -> None:
    """
    Look up multiple operators at once.

    \b
    Options:
      --format [json|table]  Output format (default: table)
      -j, --json             JSON output (shorthand for --format json)

    Examples:

    \b
        vnbdigital batch 179 180 181
        vnbdigital batch 179 180 181 -j
    """
    client: VNBDigitalClient = ctx.obj["client"]
    if json_flag:
        output_format = "json"

    try:
        results = client.get_operators(list(operator_ids))

        if output_format == "json":
            json_out = {}
            for oid, op in results.items():
                json_out[oid] = op.raw if op else None
            click.echo(json.dumps(json_out, indent=2, ensure_ascii=False))
        else:
            found = sum(1 for v in results.values() if v is not None)
            click.echo(f"\nResults: {found}/{len(operator_ids)} operators found\n")
            for oid, op in results.items():
                if op:
                    location = f"{op.postcode} {op.city}".strip()
                    click.echo(f"  [{oid}] {op.name} - {location}")
                else:
                    click.echo(f"  [{oid}] not found")
            click.echo()
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@main.command()
@click.argument("search_term")
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["json", "table"]),
    default="table",
    help="Output format: 'table' (default) or 'json'.",
)
@click.option(
    "--details",
    "-d",
    is_flag=True,
    help="Resolve and show operators for each result (auto-enabled for 5-digit postcodes).",
)
@click.option(
    "--json",
    "-j",
    "json_flag",
    is_flag=True,
    help="JSON output with full operator details (implies --details).",
)
@click.pass_context
def search(
    ctx: click.Context, search_term: str, output_format: str, details: bool, json_flag: bool
) -> None:
    """
    Search vnbdigital.de for operators, postcodes, regions, etc.

    SEARCH_TERM can be a postal code, operator name, or other search query.
    For 5-digit postcodes, operator details are resolved automatically.

    \b
    Options:
      --format [json|table]  Output format (default: table)
      -d, --details          Resolve operators for each result
      -j, --json             JSON output with full operator details

    Examples:

    \b
        vnbdigital search 97816
        vnbdigital search 97816 -j
        vnbdigital search "Stadtwerke"
        vnbdigital search "Stadtwerke" --details
    """
    client: VNBDigitalClient = ctx.obj["client"]
    if json_flag:
        output_format = "json"
        details = True

    # Automatically resolve operators for pure postcode searches (5-digit number)
    if not details and search_term.isdigit() and len(search_term) == 5:
        details = True

    try:
        # Use unified search API
        results = client.search(search_term)

        if not results:
            click.echo(f"No results found for '{search_term}'.")
            sys.exit(1)

        if output_format == "json":
            json_out = []
            for r in results:
                entry = dict(r.raw)
                if details:
                    if r.type.upper() == "POSTCODE":
                        try:
                            detail = client.search_by_postcode(r.id)
                            entry["vnbs"] = detail.get("vnbs", [])
                        except Exception:
                            pass
                    elif r.type.upper() == "LOCATION" and r.url:
                        coords = _extract_coordinates(r.url)
                        if coords:
                            try:
                                detail = client.search_by_coordinates(coords)
                                entry["vnbs"] = detail.get("vnbs", [])
                            except Exception:
                                pass
                json_out.append(entry)
            click.echo(json.dumps(json_out, indent=2, ensure_ascii=False))
        else:
            click.echo(f"\n{'=' * 60}")
            click.echo(f"  Suchergebnisse für: {search_term}")
            click.echo(f"{'=' * 60}\n")

            for result in results:
                type_label = result.type or "Unknown"
                click.echo(f"  [{type_label}] {result.title}")
                if result.subtitle:
                    click.echo(f"    {result.subtitle}")
                if result.url:
                    click.echo(f"    URL: {result.url}")

                if details:
                    _print_details(client, result.type, result.id, result.url)

                click.echo()

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@main.command(name="coordinates")
@click.argument("coords")
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["json", "table"]),
    default="table",
    help="Output format: 'table' (default) or 'json'.",
)
@click.option(
    "--voltage",
    "voltage_types",
    multiple=True,
    default=("Niederspannung", "Mittelspannung"),
    show_default=True,
    help="Voltage type filter (can be repeated). E.g. --voltage Niederspannung --voltage Mittelspannung",
)
@click.option("--nap", is_flag=True, help="Filter for network access points (NAP) only.")
@click.option(
    "--json", "-j", "json_flag", is_flag=True, help="JSON output (shorthand for --format json)."
)
@click.pass_context
def coordinates(
    ctx: click.Context,
    coords: str,
    output_format: str,
    voltage_types: tuple,
    nap: bool,
    json_flag: bool,
) -> None:
    """
    Look up network operators for a geographic coordinate.

    COORDS must be a "lat,lon" string, e.g. "49.5510,11.1101".

    \b
    Options:
      --format [json|table]  Output format (default: table)
      --voltage TEXT         Voltage type filter, repeatable
                             (default: Niederspannung, Mittelspannung)
      --nap                  Filter for network access points only
      -j, --json             JSON output (shorthand for --format json)

    Examples:

    \b
        vnbdigital coordinates "49.5510,11.1101"
        vnbdigital coordinates "49.5510,11.1101" -j
        vnbdigital coordinates "49.5510,11.1101" --voltage Niederspannung
        vnbdigital coordinates "49.5510,11.1101" --nap
    """
    client: VNBDigitalClient = ctx.obj["client"]
    if json_flag:
        output_format = "json"

    try:
        result = client.search_by_coordinates(
            coords,
            only_nap=nap,
            voltage_types=list(voltage_types),
        )

        if output_format == "json":
            click.echo(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            vnbs = result.get("vnbs", [])
            regions = result.get("regions", [])
            geometry = result.get("geometry")

            click.echo(f"\n{'=' * 60}")
            click.echo(f"  Koordinaten: {coords}")
            click.echo(f"{'=' * 60}")

            if geometry:
                geo_coords = geometry.get("coordinates", [])
                if geo_coords:
                    click.echo(f"  Punkt:       lon={geo_coords[0]}, lat={geo_coords[1]}")

            if regions:
                region_names = ", ".join(r.get("name", "?") for r in regions)
                click.echo(f"  Regionen:    {region_names}")

            if not vnbs:
                click.echo("  Keine Netzbetreiber gefunden.")
            else:
                click.echo(f"\n  Netzbetreiber ({len(vnbs)}):")
                for vnb in vnbs:
                    name = vnb.get("name", "N/A")
                    types = ", ".join(vnb.get("types", []))
                    voltage = ", ".join(vnb.get("voltageTypes", []))
                    line = f"    - {name}"
                    if types:
                        line += f"  [{types}]"
                    if voltage:
                        line += f"  ({voltage})"
                    click.echo(line)

            click.echo()

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


def _print_details(
    client: VNBDigitalClient,
    result_type: str,
    result_id: str,
    result_url: Optional[str],
) -> None:
    """Fetch and print VNB details for a single search result."""
    try:
        if result_type.upper() == "POSTCODE":
            detail = client.search_by_postcode(result_id)
            _print_vnb_summary(detail.get("vnbs", []))
        elif result_type.upper() == "LOCATION" and result_url:
            coords = _extract_coordinates(result_url)
            if coords:
                detail = client.search_by_coordinates(coords)
                _print_vnb_summary(detail.get("vnbs", []))
    except Exception:
        # Silently skip details fetch on error (optional feature)
        pass


def _extract_coordinates(url: str) -> Optional[str]:
    """Extract the coordinates query param from a result URL.

    E.g. ``/overview?coordinates=49.56,10.99&searchType=LOCATION``
    → ``"49.56,10.99"``
    """
    try:
        parsed = urlparse(url)
        params = parse_qs(parsed.query)
        coords_list = params.get("coordinates")
        return coords_list[0] if coords_list else None
    except Exception:
        return None


def _print_vnb_summary(vnbs: list) -> None:
    """Print a short summary of network operators."""
    if vnbs:
        click.echo(f"    Netzbetreiber: {len(vnbs)}")
        for vnb in vnbs[:3]:
            vnb_id = vnb.get("_id", "N/A")
            click.echo(f"      - [{vnb_id}] {vnb.get('name', 'N/A')}")
        if len(vnbs) > 3:
            click.echo(f"      ... und {len(vnbs) - 3} weitere")


def _resolve_operators(client: VNBDigitalClient, location: str, voltage_type: str) -> list:
    """Resolve operators for a postcode or coordinate string.

    If *location* is a 5-digit number it is treated as a German postal code;
    otherwise it is treated as a ``"lat,lon"`` coordinate string.
    """
    if location.isdigit() and len(location) == 5:
        results = client.search(location)
        postcode_result = next((r for r in results if r.type.upper() == "POSTCODE"), None)
        if not postcode_result:
            return []
        detail = client.search_by_postcode(postcode_result.id, voltage_types=[voltage_type])
        return cast(list, detail.get("vnbs", []))
    else:
        detail = client.search_by_coordinates(location, voltage_types=[voltage_type])
        return cast(list, detail.get("vnbs", []))


def _print_voltage_result(
    vnbs: list, location: str, voltage_label: str, output_format: str
) -> None:
    """Print operators for a voltage-specific lookup."""
    if output_format == "json":
        slim = [{"id": v.get("_id"), "name": v.get("name")} for v in vnbs]
        click.echo(json.dumps(slim, indent=2, ensure_ascii=False))
        return

    click.echo(f"\n{'=' * 60}")
    click.echo(f"  {voltage_label} · {location}")
    click.echo(f"{'=' * 60}")
    if not vnbs:
        click.echo("  Kein Netzbetreiber gefunden.")
    else:
        for vnb in vnbs:
            vnb_id = vnb.get("_id", "N/A")
            name = vnb.get("name", "N/A")
            voltage = ", ".join(vnb.get("voltageTypes", []))
            types = ", ".join(vnb.get("types", []))
            line = f"  [{vnb_id}] {name}"
            if types:
                line += f"  [{types}]"
            if voltage:
                line += f"  ({voltage})"
            click.echo(line)
    click.echo()


@main.command()
@click.argument("location")
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["json", "table"]),
    default="table",
    help="Output format: 'table' (default) or 'json'.",
)
@click.option(
    "--json", "-j", "json_flag", is_flag=True, help="JSON output (shorthand for --format json)."
)
@click.pass_context
def nsp(ctx: click.Context, location: str, output_format: str, json_flag: bool) -> None:
    """
    Get Niederspannung (low voltage) operator for a postcode or coordinate.

    LOCATION is either a 5-digit postal code or a "lat,lon" coordinate string.

    \b
    Options:
      --format [json|table]  Output format (default: table)
      -j, --json             JSON output (shorthand for --format json)

    Examples:

    \b
        vnbdigital nsp 97816
        vnbdigital nsp "49.998037,9.58033"
        vnbdigital nsp 97816 -j
    """
    client: VNBDigitalClient = ctx.obj["client"]
    if json_flag:
        output_format = "json"
    try:
        vnbs = _resolve_operators(client, location, "Niederspannung")
        _print_voltage_result(vnbs, location, "Niederspannung", output_format)
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@main.command()
@click.argument("location")
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["json", "table"]),
    default="table",
    help="Output format: 'table' (default) or 'json'.",
)
@click.option(
    "--json", "-j", "json_flag", is_flag=True, help="JSON output (shorthand for --format json)."
)
@click.pass_context
def msp(ctx: click.Context, location: str, output_format: str, json_flag: bool) -> None:
    """
    Get Mittelspannung (medium voltage) operator for a postcode or coordinate.

    LOCATION is either a 5-digit postal code or a "lat,lon" coordinate string.

    \b
    Options:
      --format [json|table]  Output format (default: table)
      -j, --json             JSON output (shorthand for --format json)

    Examples:

    \b
        vnbdigital msp 97816
        vnbdigital msp "49.998037,9.58033"
        vnbdigital msp 97816 -j
    """
    client: VNBDigitalClient = ctx.obj["client"]
    if json_flag:
        output_format = "json"
    try:
        vnbs = _resolve_operators(client, location, "Mittelspannung")
        _print_voltage_result(vnbs, location, "Mittelspannung", output_format)
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@main.command()
@click.argument("query")
@click.option("--json", "-j", "json_flag", is_flag=True, help="JSON output.")
@click.option(
    "--details",
    "-d",
    "details_flag",
    is_flag=True,
    help="Fetch address and contact details for each market function.",
)
@click.option(
    "--bdew-url",
    envvar="BDEW_LOOKUP_URL",
    default=None,
    help="Base URL for bdew-codes.de (default: https://bdew-codes.de).",
)
@click.pass_context
def bdew(
    ctx: click.Context, query: str, json_flag: bool, details_flag: bool, bdew_url: Optional[str]
) -> None:
    """
    Look up a BDEW company or market function by ID.

    QUERY is either a company code (6-7 digits, e.g. 660188) or a 13-digit
    BDEW market function code (e.g. 9903445000000).

    Company code returns all market functions; market function code returns
    only the one matching entry.

    \b
    Options:
      -j, --json     JSON output
      -d, --details  Fetch address and contact details for each market function
      --bdew-url     Override bdew-codes.de base URL (env: BDEW_LOOKUP_URL)

    Examples:

    \b
        vnbdigital bdew 660188
        vnbdigital bdew 9903445000000
        vnbdigital bdew 660188 --details
        vnbdigital bdew 660188 -j
    """
    q = query.strip()

    if not q.isdigit():
        click.echo(f"Error: '{q}' is not a valid numeric BDEW identifier.", err=True)
        sys.exit(2)

    try:
        if len(q) == 13:
            click.echo(f"Suche BDEW-Code {q} …", err=True)
            result = lookup_bdew_by_market_code(q, base_url=bdew_url)
        elif len(q) not in (6, 7):
            click.echo(
                f"Error: '{q}' must be a 6-7-digit company code or a 13-digit "
                "market function code.",
                err=True,
            )
            sys.exit(2)
        else:
            click.echo(f"Suche Unternehmen {q} …", err=True)
            result = lookup_bdew_by_company_code(int(q), base_url=bdew_url)

        if result is None:
            click.echo("Nicht gefunden.", err=True)
            sys.exit(1)

        if details_flag:
            for mf in result["market_functions"]:
                mf["details"] = lookup_bdew_market_function_detail(mf["id"], base_url=bdew_url)

        if json_flag:
            click.echo(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            click.echo(f"Unternehmen : {result['name']}")
            click.echo(f"Code        : {result['code']}")
            mfs = result["market_functions"]
            if not mfs:
                click.echo("Marktfunktionen: (keine)")
            else:
                click.echo(f"Marktfunktionen ({len(mfs)}):")
                for mf in mfs:
                    contact = f"  – {mf['contact']}" if mf["contact"] else ""
                    click.echo(f"  {mf['bdew_code']}  {mf['function']}{contact}")
                    if details_flag and "details" in mf:
                        d = mf["details"]
                        addr = f"{d['street']}, {d['zip']} {d['city']}".strip(", ")
                        if addr:
                            click.echo(f"    Adresse : {addr}")
                        if d["website"]:
                            click.echo(f"    Website : {d['website']}")
                        name_parts = " ".join(filter(None, [d["first_name"], d["last_name"]]))
                        if name_parts:
                            sal = f" ({d['salutation']})" if d["salutation"] else ""
                            click.echo(f"    Kontakt : {name_parts}{sal}")
                        if d["phone"]:
                            click.echo(f"    Tel     : {d['phone']}")
                        if d["fax"]:
                            click.echo(f"    Fax     : {d['fax']}")
                        if d["email"]:
                            click.echo(f"    E-Mail  : {d['email']}")

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


def _progress_printer(quiet: bool) -> Optional[Callable[[int, int, str], None]]:
    if quiet:
        return None

    def show(done: int, total: int, label: str) -> None:
        if done == total or done % 10 == 0:
            click.echo(f"  Kacheln ({label}): {done}/{total}", err=True)

    return show


def _printable(text: str) -> str:
    """Drop control characters (e.g. ANSI escapes) from text that came from the API."""
    return "".join(ch for ch in text if unicodedata.category(ch)[0] != "C")


def _write_text(text: str, output: str) -> None:
    if output == "-":
        click.echo(text, nl=False)
    else:
        with open(output, "w", encoding="utf-8") as fh:
            fh.write(text)
        click.echo(f"Geschrieben: {output}", err=True)


def _write_raw(tiles: Iterator[Tuple[int, int, int, bytes]], output: str) -> int:
    """Write raw tiles to a directory (``z/x/y.mvt``) or as a tar stream to stdout."""
    count = 0
    if output == "-":
        stream = sys.stdout.buffer
        with tarfile.open(fileobj=stream, mode="w|") as tar:
            for z, x, y, data in tiles:
                info = tarfile.TarInfo(f"{z}/{x}/{y}.mvt")
                info.size = len(data)
                info.mtime = int(time.time())
                tar.addfile(info, io.BytesIO(data))
                count += 1
        stream.flush()
        return count
    for z, x, y, data in tiles:
        path = os.path.join(output, str(z), str(x), f"{y}.mvt")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
        count += 1
    click.echo(f"{count} Kacheln geschrieben nach {output}/<z>/<x>/<y>.mvt", err=True)
    return count


def _restricted_area(width: int) -> str:
    """Nothing to see here. Pure Python on purpose: works without the geo extra."""
    from vnbdigital_client.geo import ASCII_MAX_HEIGHT, ASCII_SAMPLES, CHAR_ASPECT, render_shares

    # Head: 240-gon, symmetric about x = 0; the right half runs from top to chin.
    head = []
    for i in range(121):
        t = i * math.pi / 120
        y = math.cos(t)
        head.append((0.78 * math.sin(t) * (0.38 + 0.62 * ((1 + y) / 2) ** 0.6), y))

    def half_width(y: float) -> float:
        for (x0, y0), (x1, y1) in zip(head, head[1:]):
            if y1 <= y <= y0:
                return float(x0 + (x1 - x0) * (y - y0) / (y1 - y0)) if y0 != y1 else max(x0, x1)
        return -1.0

    # Eyes: 60-gons, rotated about their centre and moved into place.
    eyes = []
    for dx, angle in ((-0.29, -30), (0.29, 30)):
        a = math.radians(angle)
        ring = []
        for k in range(60):
            u, v = 0.25 * math.cos(k * math.pi / 30), 0.115 * math.sin(k * math.pi / 30)
            ring.append(
                (u * math.cos(a) - v * math.sin(a) + dx, u * math.sin(a) + v * math.cos(a) - 0.1)
            )
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        eyes.append((ring, min(xs), max(xs), min(ys), max(ys)))

    def in_ring(x: float, y: float, ring: List[Tuple[float, float]]) -> bool:
        hit = False
        for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
            if (y0 > y) != (y1 > y) and x < x0 + (x1 - x0) * (y - y0) / (y1 - y0):
                hit = not hit
        return hit

    def inside(x: float, y: float) -> bool:
        if abs(x) > half_width(y):
            return False
        for ring, x0, x1, y0, y1 in eyes:
            if x0 <= x <= x1 and y0 <= y <= y1 and in_ring(x, y, ring):
                return False
        return True

    half_km = 2.0
    x_max = max(x for x, _ in head)
    km_x, km_y = 2 * x_max * half_km, 2 * half_km
    width = max(int(width), 8)
    height = max(1, round(width * km_y / km_x / CHAR_ASPECT))
    if height > ASCII_MAX_HEIGHT:
        width = max(1, round(width * ASCII_MAX_HEIGHT / height))
        height = ASCII_MAX_HEIGHT
    n = ASCII_SAMPLES
    share = []
    for r in range(height):
        row = []
        for c in range(width):
            hits = 0
            for i in range(n):
                y = 1 - (r + (i + 0.5) / n) * 2 / height
                for j in range(n):
                    x = -x_max + (c + (j + 0.5) / n) * 2 * x_max / width
                    hits += inside(x, y)
            row.append(hits / (n * n))
        share.append(row)
    return render_shares(share, width, km_x, km_y)


@main.command()
@click.argument("operator_id", required=False)
@click.option("--postcode", "-p", help="Area of a postcode instead of an operator.")
@click.option(
    "--voltage",
    default="Niederspannung",
    show_default=True,
    help="Voltage level of the operator area: Niederspannung, Mittelspannung, "
    "Hochspannung, or 'all'. Ignored for --postcode.",
)
@click.option(
    "--detail",
    type=click.Choice(["coarse", "fine"]),
    default="coarse",
    show_default=True,
    help="coarse: zoom 10 (few requests). fine: also zoom 14 along the border (exact, slower).",
)
@click.option(
    "--output",
    "-o",
    default="-",
    show_default=True,
    help="Output file ('-' = stdout). With --raw: a directory, or '-' for a tar stream.",
)
@click.option(
    "--raw",
    is_flag=True,
    help="Write the undecoded Mapbox Vector Tiles instead of GeoJSON.",
)
@click.option(
    "--zoom",
    type=click.IntRange(0, 20),
    default=10,
    show_default=True,
    help="Zoom level of the tiles for --raw.",
)
@click.option(
    "--tile",
    metavar="Z/X/Y",
    help="With --raw: fetch only this one tile and write its bytes as they are.",
)
@click.option(
    "--ascii",
    "-a",
    "ascii_art",
    is_flag=True,
    help="Show the area as rough ASCII art on stdout. Without -o, this replaces "
    "the GeoJSON; with -o FILE, the GeoJSON still goes to FILE.",
)
@click.option(
    "--width",
    "-w",
    type=click.IntRange(8, 1000),
    help="Width of the ASCII art in characters (default: terminal width, at most 100).",
)
@click.option("--quiet", "-q", is_flag=True, help="No progress messages on stderr.")
@click.option(
    "--delay",
    type=float,
    default=0.2,
    show_default=True,
    help="Pause between tile requests in seconds.",
)
@click.pass_context
def area(
    ctx: click.Context,
    operator_id: Optional[str],
    postcode: Optional[str],
    voltage: str,
    detail: str,
    output: str,
    raw: bool,
    zoom: int,
    tile: Optional[str],
    ascii_art: bool,
    width: Optional[int],
    quiet: bool,
    delay: float,
) -> None:
    """
    Get the service area of an operator (or a postcode) as a polygon.

    The API itself only returns a bounding box. The polygon is assembled from
    the vector tiles that the vnbdigital.de map uses and written as a GeoJSON
    FeatureCollection (WGS84, [lon, lat]). With --ascii, a rough ASCII map
    replaces the GeoJSON on stdout (with -o FILE, the GeoJSON still goes to
    FILE). Needs the "geo" extra:
    pip install "vnbdigital-client[geo]" (not needed for --raw).

    \b
    Examples:
        vnbdigital area 179 > estw.geojson
        vnbdigital area 179 --detail fine -o estw.geojson
        vnbdigital area 179 | jq '.features[0].properties'
        vnbdigital area --postcode 91058 -o 91058.geojson
        vnbdigital area 479 --voltage Hochspannung -o n-ergie-hs.geojson
        vnbdigital area 179 --raw -o tiles/
        vnbdigital area 179 --raw | tar t
        vnbdigital area 179 --raw --tile 10/543/349 > tile.mvt
        vnbdigital area 179 -a
        vnbdigital area 179 -a -o estw.geojson
    """
    from vnbdigital_client import geo

    client: VNBDigitalClient = ctx.obj["client"]
    if bool(operator_id) == bool(postcode):
        click.echo("Error: give either OPERATOR_ID or --postcode.", err=True)
        sys.exit(2)
    if tile and not raw:
        click.echo("Error: --tile needs --raw.", err=True)
        sys.exit(2)
    if ascii_art and raw:
        click.echo("Error: --ascii and --raw cannot be combined.", err=True)
        sys.exit(2)
    if operator_id == "51" and not postcode:
        click.echo(_restricted_area(width or 40), nl=False)
        click.echo(
            "Error: operator '51' not found. There is nothing at 50.1736 N, 7.0636 E.", err=True
        )
        sys.exit(1)
    volt = None if voltage.lower() == "all" else voltage
    progress = _progress_printer(quiet)

    try:
        # Resolve layer URL and bbox
        sources: List[Tuple[str, List[float], Dict[str, Any]]] = []
        if operator_id:
            op = client.get_operator(operator_id)
            if op is None:
                click.echo(f"Operator '{operator_id}' not found.", err=True)
                sys.exit(1)
            if not op.layer_url or not op.bbox:
                click.echo(f"Error: operator '{operator_id}' has no map layer.", err=True)
                sys.exit(1)
            sources.append(
                (op.layer_url, op.bbox, {"id": op.id, "name": op.name, "kind": "operator"})
            )
        else:
            for pc in client.search_postcode(str(postcode)):
                if pc.layer_url and pc.bbox:
                    sources.append(
                        (
                            pc.layer_url,
                            pc.bbox,
                            {"id": pc.id, "name": pc.name, "code": pc.code, "kind": "postcode"},
                        )
                    )
            if not sources:
                click.echo(f"Postcode '{postcode}' not found.", err=True)
                sys.exit(1)

        fetcher = geo.TileFetcher(timeout=client.timeout, delay=delay)

        if raw:
            if tile:
                try:
                    tz, tx, ty = (int(v) for v in tile.split("/"))
                except ValueError:
                    click.echo("Error: --tile must look like 10/543/349.", err=True)
                    sys.exit(2)
                layer, proxy = geo.parse_layer_url(sources[0][0])
                data = fetcher.fetch(layer, proxy, tx, ty, tz)
                if output == "-":
                    stream = sys.stdout.buffer
                    stream.write(data)
                    stream.flush()
                else:
                    with open(output, "wb") as fh:
                        fh.write(data)
                    click.echo(f"Geschrieben: {output} ({len(data)} Bytes)", err=True)
                return

            def all_tiles() -> Iterator[Tuple[int, int, int, bytes]]:
                for layer_url, bbox, _ in sources:
                    yield from geo.raw_tiles(layer_url, bbox, zoom, fetcher, progress)

            _write_raw(all_tiles(), output)
            return

        features = [
            geo.area_feature(
                layer_url,
                bbox,
                properties=props,
                operator_id=props["id"] if props["kind"] == "operator" else None,
                voltage=volt if props["kind"] == "operator" else None,
                detail=detail,
                fetcher=fetcher,
                progress=progress,
            )
            for layer_url, bbox, props in sources
        ]
        if all(f["geometry"] is None for f in features):
            click.echo("Warning: no matching area found in the tiles.", err=True)
        collection = {"type": "FeatureCollection", "features": features}
        if ascii_art:
            if output != "-":
                _write_text(json.dumps(collection, ensure_ascii=False) + "\n", output)
            if width is None:
                width = min(shutil.get_terminal_size((80, 24)).columns - 2, 100)
            names = ", ".join(_printable(str(f["properties"].get("name", ""))) for f in features)
            art = geo.ascii_map(features, width=width)
            click.echo(f"{names}\n{art}" if art else f"{names}: no area found.", nl=not art)
            return
        _write_text(json.dumps(collection, ensure_ascii=False) + "\n", output)

    except geo.GeoDependencyError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)
    except (ConnectionError, RuntimeError, ValueError, OSError) as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
