#!/usr/bin/env python3
"""
cslib_to_dot.py — Fetch the live Cslib module index and emit a Graphviz DOT file.

Source: https://api.cslib.io/docs/Cslib.html

Edges follow the namespace hierarchy (parent → direct child only):
    Cslib → Cslib.Algorithms → Cslib.Algorithms.Lean → Cslib.Algorithms.Lean.TimeM

Use --cluster-depth N to control how many levels below the root produce
nested subgraph clusters.  Default is 1 (one flat ring of clusters).

    --cluster-depth 1   Cslib.Algorithms  (flat, current behaviour)
    --cluster-depth 2   Cslib.Algorithms  wraps  Cslib.Algorithms.Lean  (nested)

Usage:
    python cslib_to_dot.py                        # writes cslib.dot
    python cslib_to_dot.py -o output.dot
    python cslib_to_dot.py --cluster-depth 2
    python cslib_to_dot.py --url <other-url>

Requirements:
    pip install requests beautifulsoup4
"""

import argparse
import colorsys
import re
import sys
from collections import defaultdict

import requests
from bs4 import BeautifulSoup

SOURCE_URL     = "https://api.cslib.io/docs/Cslib.html"
DEFAULT_OUTPUT = "cslib.dot"
_RE_SAFE_ID    = re.compile(r"[^A-Za-z0-9_]")


# ── Helpers ───────────────────────────────────────────────────────────────────

def node_id(name: str) -> str:
    return _RE_SAFE_ID.sub("_", name)

def last(name: str) -> str:
    return name.rsplit(".", 1)[-1]

def hsv_hex(h: float, s: float, v: float) -> str:
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return f"#{int(r*255):02X}{int(g*255):02X}{int(b*255):02X}"

def depth_below_root(root: str, node: str) -> int:
    """Number of components in node beyond root. 'Cslib.A.B' with root 'Cslib' → 2."""
    return node[len(root):].count(".")

def ancestor_at_depth(root: str, node: str, depth: int) -> str:
    """Return the ancestor of node that is exactly `depth` levels below root."""
    parts = node.split(".")
    root_depth = root.count(".") + 1
    return ".".join(parts[:root_depth + depth])


# ── Core graph construction ───────────────────────────────────────────────────

def all_nodes_and_edges(root: str, leaves: list[str]) -> tuple[set[str], set[tuple[str, str]]]:
    """Single pass: expand every ancestor and record parent → child edges."""
    nodes: set[str] = set(leaves)
    edges: set[tuple[str, str]] = set()
    for leaf in leaves:
        parts = leaf.split(".")
        for depth in range(len(parts), 0, -1):
            node   = ".".join(parts[:depth])
            parent = ".".join(parts[:depth - 1]) if depth > 1 else root
            nodes.add(node)
            edges.add((parent, node))
    return nodes, edges


# ── Cluster colour assignment ─────────────────────────────────────────────────

def cluster_colours(root: str, nodes: set[str], cluster_depth: int) -> dict[str, tuple[str, str]]:
    """
    Returns fill, border for every node that acts as a cluster header.

    Level-1 clusters are spread evenly across the hue wheel.
    Deeper clusters inherit their parent's hue but get progressively more
    saturated / slightly darker fills so nesting is visually legible.
    """
    # Collect all cluster-header nodes (nodes 1..cluster_depth levels below root)
    headers: set[str] = set()
    for node in nodes:
        d = depth_below_root(root, node)
        if 1 <= d <= cluster_depth:
            headers.add(node)

    # Assign hues based on level-1 ancestors
    level1 = sorted({ancestor_at_depth(root, h, 1) for h in headers})
    hue_of = {key: i / len(level1) for i, key in enumerate(level1)} if level1 else {}

    colours: dict[str, tuple[str, str]] = {}
    for header in headers:
        d   = depth_below_root(root, header)
        l1  = ancestor_at_depth(root, header, 1)
        hue = hue_of.get(l1, 0.0)
        # Deeper levels: more saturated fill, darker border
        fill   = hsv_hex(hue, 0.08 + 0.10 * (d - 1), 0.99 - 0.04 * (d - 1))
        border = hsv_hex(hue, 0.60 + 0.12 * (d - 1), 0.70 - 0.04 * (d - 1))
        colours[header] = (fill, border)

    return colours


# ── Recursive cluster emitter ─────────────────────────────────────────────────

def emit_clusters(
    root: str,
    nodes: set[str],
    leaves: set[str],
    colours: dict[str, tuple[str, str]],
    cluster_depth: int,
    parent: str,
    current_depth: int,
    indent: str,
    counter: list[int],      # mutable int to give each subgraph a unique index
    lines: list[str],
) -> None:
    """
    Recursively emit subgraph blocks for all children of `parent` that are
    cluster headers, then emit plain node declarations for non-cluster children.
    """
    # Direct children of parent that are cluster headers at the next depth
    child_clusters = sorted(
        n for n in nodes
        if depth_below_root(root, n) == current_depth
        and n.startswith(parent + ".")
        and n in colours
    )
    # Direct children of parent that are NOT cluster headers (plain nodes)
    plain_nodes = sorted(
        n for n in nodes
        if depth_below_root(root, n) == current_depth
        and n.startswith(parent + ".")
        and n not in colours
    )
    # Also plain nodes that live deeper but have no cluster wrapping them
    # (happens when cluster_depth < actual tree depth — remaining nodes go flat)
    if current_depth == cluster_depth:
        # All descendants of parent that are NOT themselves cluster headers
        deep_nodes = sorted(
            n for n in nodes
            if n.startswith(parent + ".")
            and n not in colours
            and depth_below_root(root, n) > current_depth
        )
        plain_nodes = sorted(set(plain_nodes) | set(deep_nodes))

    for cluster in child_clusters:
        fill, border = colours[cluster]
        idx = counter[0]; counter[0] += 1
        lines.append(f'{indent}subgraph cluster_{idx} {{')
        lines.append(f'{indent}  label="{last(cluster)}"; style=filled; fillcolor="{fill}"; color="{border}";')
        emit_clusters(root, nodes, leaves, colours, cluster_depth,
                      cluster, current_depth + 1, indent + "  ", counter, lines)
        lines.append(f'{indent}}}')

    for mod in plain_nodes:
        shape = "box"     if mod in leaves else "ellipse"
        fsize = 10        if mod in leaves else 9
        lines.append(f'{indent}{node_id(mod)} [label="{last(mod)}", shape={shape}, fontsize={fsize}];')


# ── Fetch ─────────────────────────────────────────────────────────────────────

def fetch_imports(url: str) -> list[str]:
    print(f"Fetching {url} …")
    resp = requests.get(url, timeout=15, headers={"User-Agent": "cslib-dot-generator/1.0"})
    resp.raise_for_status()

    soup   = BeautifulSoup(resp.text, "html.parser")
    header = soup.find(re.compile(r"^h[1-6]$"), string=re.compile(r"^\s*Imports\s*$"))

    if header:
        links = []
        for sibling in header.find_next_siblings():
            if sibling.name and re.match(r"^h[1-6]$", sibling.name):
                break
            links.extend(sibling.find_all("a", href=True))
    else:
        print("WARNING: 'Imports' heading not found — scraping all links.", file=sys.stderr)
        links = soup.find_all("a", href=re.compile(r"\.html$"))

    modules = [
        href.replace("/", ".").removesuffix(".html")
        for a in links
        if (href := a["href"].removeprefix("./"))
    ]
    print(f"  {len(modules)} modules found.")
    return modules


# ── DOT generation ────────────────────────────────────────────────────────────

def build_dot(root: str, imports: list[str], cluster_depth: int) -> str:
    nodes, edges = all_nodes_and_edges(root, imports)
    leaves       = set(imports)
    colours      = cluster_colours(root, nodes, cluster_depth)

    lines = [
        "digraph Cslib {",
        "  rankdir=LR;",
        '  node [shape=box, style=filled, fontname="Helvetica", fontsize=10];',
        "  edge [arrowsize=0.6];",
        "",
        f'  {node_id(root)} [label="{root}", fillcolor="#4A90D9", fontcolor=white, style="filled,bold"];',
        "",
    ]

    counter = [0]
    emit_clusters(root, nodes, leaves, colours, cluster_depth,
                  root, 1, "  ", counter, lines)

    lines += ["", "  // Edges"]
    for parent, child in sorted(edges):
        lines.append(f"  {node_id(parent)} -> {node_id(child)};")
    lines.append("}")

    return "\n".join(lines) + "\n"


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-o", "--output",        default=DEFAULT_OUTPUT, help=f"Output path (default: {DEFAULT_OUTPUT})")
    parser.add_argument("--url",                 default=SOURCE_URL,     help=f"Source URL (default: {SOURCE_URL})")
    parser.add_argument("--cluster-depth", "-d", default=1, type=int, metavar="N",
                        help="How many levels below root produce nested clusters (default: 1)")
    args = parser.parse_args()

    if args.cluster_depth < 1:
        sys.exit("ERROR: --cluster-depth must be >= 1")

    try:
        imports = fetch_imports(args.url)
    except requests.exceptions.RequestException as e:
        sys.exit(f"ERROR: {e}")

    if not imports:
        sys.exit("ERROR: No imports found. Check the URL or page structure.")

    dot = build_dot("Cslib", imports, args.cluster_depth)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(dot)
    print(f"Written to {args.output}  —  paste at https://dreampuf.github.io/GraphvizOnline/")


if __name__ == "__main__":
    main()
