#!/usr/bin/env python3
"""Render HotelHub PlantUML sources safely; remote rendering is opt-in."""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIAGRAMS = ROOT / "docs" / "diagrams"
EXPORTS = DIAGRAMS / "exports"
SERVER = "https://www.plantuml.com/plantuml/svg/"
ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"
MAX_RESPONSE = 10 * 1024 * 1024


def encode_plantuml(source):
    compressor = zlib.compressobj(level=9, wbits=-15)
    data = compressor.compress(source) + compressor.flush()
    result = []
    for index in range(0, len(data), 3):
        block = data[index:index + 3]
        value = int.from_bytes(block.ljust(3, b"\0"), "big")
        result.extend(ALPHABET[(value >> shift) & 63] for shift in (18, 12, 6, 0))
    return "".join(result)


def validate_svg(data):
    if len(data) > MAX_RESPONSE:
        raise ValueError("response exceeds size limit")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValueError("response is not valid XML") from exc
    if root.tag != "{http://www.w3.org/2000/svg}svg":
        raise ValueError("response is not an SVG document")
    if not any(element.tag.rsplit("}", 1)[-1] in {"path", "rect", "text", "line", "polygon", "ellipse", "circle", "image"} for element in root.iter()):
        raise ValueError("SVG contains no graphical content")
    # PlantUML may return an SVG with HTTP 200 for a syntax error.
    visible = " ".join(root.itertext()).lower()
    markers = ("syntax error", "error found in diagram", "diagram description contains errors", "cannot parse", "plantuml error")
    if any(marker in visible for marker in markers):
        raise ValueError("PlantUML returned an error diagram")
    if any("error" in element.attrib.get("class", "").lower().split() for element in root.iter()):
        raise ValueError("SVG contains an error marker")


def render_local(source, executable, jar):
    command = [executable, "-Djava.awt.headless=true", "-jar", str(jar), "-tsvg", "-pipe"] if jar else [executable, "-tsvg", "-pipe"]
    environment = os.environ.copy()
    environment["PLANTUML_SECURITY_PROFILE"] = "SECURE"
    result = subprocess.run(command, input=source, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=120, check=False, env=environment)
    if result.returncode:
        raise RuntimeError("local PlantUML failed: " + result.stderr.decode("utf-8", "replace")[:500])
    return result.stdout


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("server redirects are not allowed")


def render_server(source):
    request = urllib.request.Request(SERVER + encode_plantuml(source), headers={"Accept": "image/svg+xml"})
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(request, timeout=60) as response:
        if response.status != 200 or response.headers.get_content_type() != "image/svg+xml":
            raise ValueError("server did not return an SVG response")
        if response.headers.get("X-PlantUML-Diagram-Error"):
            raise ValueError("server reported a PlantUML diagram error")
        return response.read(MAX_RESPONSE + 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path, help="local PlantUML jar (requires java)")
    parser.add_argument("--server", action="store_true", help="explicitly opt in to send each diagram source to the official PlantUML server")
    args = parser.parse_args()
    sources = sorted(DIAGRAMS.rglob("*.puml"))
    if not sources:
        print("No PlantUML sources found.", file=sys.stderr)
        return 1
    names = {}
    for source in sources:
        name = source.stem
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
            print(f"Invalid lowercase kebab-case basename: {source}", file=sys.stderr)
            return 1
        if name in names:
            print(f"Duplicate basename: {names[name]} and {source}", file=sys.stderr)
            return 1
        names[name] = source
    executable = shutil.which("java" if args.jar else "plantuml")
    if args.jar and (not args.jar.is_file() or not executable):
        print("The requested local jar or Java is unavailable.", file=sys.stderr)
        return 1
    if not executable and not args.server:
        for path in sources:
            print(f"FAIL {path.relative_to(ROOT)}: no local renderer; supply --jar or opt in with --server", file=sys.stderr)
        return 1
    EXPORTS.mkdir(parents=True, exist_ok=True)
    failures = 0
    for name, path in names.items():
        temporary = None
        try:
            if path.is_symlink() or not path.resolve().is_relative_to(DIAGRAMS.resolve()):
                raise ValueError("diagram source must be a regular file inside docs/diagrams")
            source = path.read_bytes()
            if re.search(rb"(?im)^\s*!\s*(?:include\w*|import|theme)\b", source):
                raise ValueError("external file and network includes are not allowed")
            # Only the selected .puml file is passed to the renderer.
            data = render_local(source, executable, args.jar) if executable else render_server(source)
            validate_svg(data)
            with tempfile.NamedTemporaryFile(dir=EXPORTS, suffix=".tmp", delete=False) as output:
                temporary = Path(output.name)
                output.write(data)
            temporary.replace(EXPORTS / (name + ".svg"))
            print(f"OK   {path.relative_to(ROOT)} -> {name}.svg")
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired, urllib.error.URLError) as exc:
            failures += 1
            print(f"FAIL {path.relative_to(ROOT)}: {exc}", file=sys.stderr)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
