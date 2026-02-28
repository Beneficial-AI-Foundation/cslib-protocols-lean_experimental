#!/usr/bin/env python3
"""
open_graphviz.py
----------------
Opens https://dreampuf.github.io/GraphvizOnline/ in the default browser
with DOT content pre-loaded, sourced from either:

  • A local .dot file:
        python open_graphviz.py graph.dot

  • The live Cslib docs URL (generates DOT on the fly via cslib_to_dot.py):
        python open_graphviz.py --cslib
        python open_graphviz.py --cslib --url https://api.cslib.io/docs/Cslib.html

  • Stdin (pipe):
        cat graph.dot | python open_graphviz.py -
        python cslib_to_dot.py | python open_graphviz.py -

Requirements (only for --cslib mode):
    pip install requests beautifulsoup4
    cslib_to_dot.py must be in the same directory.
"""

import argparse
import sys
import urllib.parse
import webbrowser
from pathlib import Path

GRAPHVIZ_ONLINE = "https://dreampuf.github.io/GraphvizOnline/?engine=fdp"
CSLIB_URL       = "https://api.cslib.io/docs/Cslib.html"
URL_WARN_KB     = 1024   # warn if encoded URL exceeds this size


# ── DOT loaders ───────────────────────────────────────────────────────────────

def load_dot_file(path: str) -> str:
    """Read DOT content from a file path, or stdin if path is '-'."""
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def load_dot_from_cslib(url: str) -> str:
    """
    Delegate entirely to cslib_to_dot.py — fetch the live Cslib doc page,
    infer clusters, and return a DOT string.  No logic is duplicated here.
    """
    # cslib_to_dot.py must live alongside this script
    here = Path(__file__).parent
    sys.path.insert(0, str(here))
    try:
        import cslib_to_dot as csl
    except ModuleNotFoundError:
        print("ERROR: cslib_to_dot.py not found. Place it in the same directory.", file=sys.stderr)
        sys.exit(1)

    try:
        modules = csl.fetch_imports(url)
    except Exception as e:                          # requests errors, HTTP errors, …
        print(f"ERROR: Could not fetch URL — {e}", file=sys.stderr)
        sys.exit(1)

    if not modules:
        print("ERROR: No imports found at that URL.", file=sys.stderr)
        sys.exit(1)

    return csl.build_dot("Cslib", modules)


# ── Browser launcher ──────────────────────────────────────────────────────────

def open_in_browser(dot: str) -> None:
    """URL-encode the DOT string into the fragment and open the default browser."""
    url     = f"{GRAPHVIZ_ONLINE}#{urllib.parse.quote(dot, safe='')}"
    size_kb = len(url) / 1024
    if size_kb > URL_WARN_KB:
        print(f"WARNING: URL is {size_kb:.0f} KB — some browsers may truncate it.")
    else:
        print(f"URL size: {size_kb:.1f} KB")
    webbrowser.open(url)


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Open GraphvizOnline pre-loaded with a DOT graph.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python open_graphviz.py graph.dot\n"
            "  python open_graphviz.py -                    # pipe from stdin\n"
            "  python open_graphviz.py --cslib\n"
            "  python open_graphviz.py --cslib --url https://api.cslib.io/docs/Cslib.html\n"
        ),
    )

    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("dotfile", nargs="?", metavar="FILE",
                        help="Path to a .dot file, or '-' for stdin.")
    source.add_argument("--cslib", action="store_true",
                        help="Fetch and generate DOT from the live Cslib docs.")
    parser.add_argument("--url", default=CSLIB_URL,
                        help=f"Cslib docs URL (used with --cslib, default: {CSLIB_URL})")

    args = parser.parse_args()

    try:
        dot = (
            load_dot_from_cslib(args.url)
            if args.cslib
            else load_dot_file(args.dotfile)
        )
    except FileNotFoundError:
        print(f"ERROR: File not found — {args.dotfile}", file=sys.stderr)
        sys.exit(1)

    if not dot.strip():
        print("ERROR: DOT content is empty.", file=sys.stderr)
        sys.exit(1)

    open_in_browser(dot)


if __name__ == "__main__":
    main()
