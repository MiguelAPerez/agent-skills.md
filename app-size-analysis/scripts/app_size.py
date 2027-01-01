#!/usr/bin/env python3
"""Measure an Apple .app bundle and say where its bytes go.

Prints the JSON the app-size-analysis skill's drawing takes: the bundle by kind
of file, and each large binary by source folder (from its dSYM).

    app_size.py <App.app | App.xcarchive> [--dsyms DIR] [--root PROJECT_DIR]

Standard library only. Needs Xcode's command line tools (size, dwarfdump).
"""
import argparse
import collections
import glob
import json
import os
import plistlib
import re
import subprocess
import sys
import tempfile
import zipfile

MB = 1048576
MACHO = {b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"}


def run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace").stdout


def is_macho(path):
    try:
        with open(path, "rb") as f:
            return f.read(4) in MACHO
    except OSError:
        return False


def mb(n):
    return round(n / MB, 1)


def kind_of(rel):
    """The bundle bar's segment for a file that isn't a large binary."""
    ext = os.path.splitext(rel)[1].lower()
    if rel.startswith(("PlugIns/", "Extensions/", "Watch/")):
        return "Extensions"
    if ext == ".car" or ext in (".png", ".jpg", ".jpeg", ".heic", ".pdf", ".svg"):
        return "Images and icons"
    if ext in (".ttf", ".otf", ".ttc"):
        return "Fonts"
    if ".lproj/" in rel:
        return "Translations"
    if ext in (".mp4", ".mov", ".m4a", ".mp3", ".wav", ".caf"):
        return "Audio and video"
    if ext in (".mlmodelc", ".mlmodel", ".bin", ".gguf"):
        return "Models"
    if ext in (".json", ".plist", ".txt", ".html", ".js", ".css", ".db", ".sqlite"):
        return "Data files"
    return "Other"


def sections(binary):
    """Section sizes by name, added up over every architecture in the file."""
    out, seg = {}, ""
    for line in run("size", "-m", "-arch", "all", binary).splitlines():
        m = re.match(r"Segment (\S+): (\d+)", line)
        if m:
            seg = m.group(1)
            continue
        m = re.match(r"\s+Section (\S+): (\d+)", line)
        if m and "zerofill" not in line:
            name = f"{seg},{m.group(1)}"
            out[name] = out.get(name, 0) + int(m.group(2))
    return out


def group_of(path, root):
    """(group, subgroup) for a source file: a package, or a project folder."""
    m = re.search(r"SourcePackages/checkouts/([^/]+)/", path)
    if m:
        return "Package: " + m.group(1), None
    if root and path.startswith(root + "/"):
        parts = path[len(root) + 1:].split("/")[:-1]
        if "Sources" in parts:  # a local package: Sources/<Module>/<folder>
            parts = parts[parts.index("Sources") + 1:]
        if not parts:
            return "(project root)", None
        if len(parts) == 1:
            return parts[0], None
        return "/".join(parts[:2]), parts[2] if len(parts) > 2 else None
    if "/DerivedData/" in path or path.startswith("<"):
        return "Generated sources", None
    return "Outside the project", None


def code_by_folder(dwarf, root):
    """Bytes of machine code per source folder, from the dSYM's address ranges."""
    groups = collections.Counter()
    subs = collections.defaultdict(collections.Counter)
    files = collections.Counter()
    # One architecture at a time: each numbers its compile units from zero.
    for arch in run("lipo", "-archs", dwarf).split():
        add_arch(dwarf, arch, root, groups, subs, files)
    return groups, subs, files


def add_arch(dwarf, arch, root, groups, subs, files):
    """Add one architecture's code to the running totals."""
    units, cur = {}, None
    for line in run("dwarfdump", f"--arch={arch}", "--debug-info", "-r", "0", dwarf).splitlines():
        m = re.match(r"0x([0-9a-f]+): Compile Unit:", line)
        if m:
            cur = int(m.group(1), 16)
            units[cur] = ["", ""]
            continue
        if cur is None:
            continue
        m = re.search(r'DW_AT_name\s+\("(.*)"\)', line)
        if m and not units[cur][0]:
            units[cur][0] = m.group(1)
        m = re.search(r'DW_AT_comp_dir\s+\("(.*)"\)', line)
        if m:
            units[cur][1] = m.group(1)
    cur = None
    for line in run("dwarfdump", f"--arch={arch}", "--debug-aranges", dwarf).splitlines():
        m = re.search(r"cu_offset = 0x([0-9a-f]+)", line)
        if m:
            cur = int(m.group(1), 16)
            continue
        m = re.match(r"\[0x([0-9a-f]+), 0x([0-9a-f]+)\)", line)
        if not m or cur not in units:
            continue
        size = int(m.group(2), 16) - int(m.group(1), 16)
        name, comp_dir = units[cur]
        path = name if name.startswith("/") else os.path.join(comp_dir, name)
        group, sub = group_of(path, root)
        groups[group] += size
        if sub:
            subs[group][sub] += size
        files[path] += size


def binary_report(path, name, dsyms, root, top):
    size = os.path.getsize(path)
    secs = sections(path)
    text = secs.get("__TEXT,__text", 0)
    typeref = secs.get("__TEXT,__swift5_typeref", 0)
    rows, notes, biggest = [], [], []
    dwarf = None
    if dsyms:
        hits = glob.glob(os.path.join(glob.escape(dsyms), "*.dSYM", "Contents", "Resources", "DWARF", name))
        dwarf = hits[0] if hits else None
    attributed = 0
    if dwarf:
        groups, subs, files = code_by_folder(dwarf, root)
        attributed = sum(groups.values())
        shown = groups.most_common(top)
        rest = attributed - sum(v for _, v in shown)
        for group, v in shown:
            row = {"label": group, "mb": mb(v)}
            if v > 0.25 * attributed and subs[group]:
                kids = subs[group].most_common(4)
                row["sub"] = [{"label": k, "mb": mb(s)} for k, s in kids]
                other = v - sum(s for _, s in kids)
                if other > 0.05 * MB:
                    row["sub"].append({"label": "the rest", "mb": mb(other)})
            rows.append(row)
        if rest > 0.05 * MB:
            rows.append({"label": f"{len(groups) - top} smaller folders", "mb": mb(rest)})
        biggest = [{"file": os.path.relpath(p, root) if root and p.startswith(root) else p, "kb": round(v / 1024)}
                   for p, v in files.most_common(15)]
        if text > attributed:
            # Under whole-module builds the compiler pins shared helpers (specializations,
            # value witnesses) to one file or to none.
            rows.append({"label": "Shared generated code", "mb": mb(text - attributed)})
    else:
        rows.append({"label": "Machine code (no dSYM to split it)", "mb": mb(text)})
        notes.append("No dSYM found for this binary: pass --dsyms to split its code by folder.")
    if typeref > 0.02 * size:
        rows.append({"label": "Swift type names", "mb": mb(typeref)})
    else:
        typeref = 0
    rows.append({"label": "Data, symbols, unwind tables", "mb": mb(size - text - typeref)})
    rows.sort(key=lambda r: -r["mb"])
    local_symbols = sum(1 for line in run("nm", "-U", path).splitlines() if re.search(r" [a-z] ", line))
    if local_symbols > 5000:
        notes.append(f"{local_symbols} local symbols are still in the binary: it isn't stripped.")
    return {"name": name, "mb": mb(size), "rows": rows, "biggest_files": biggest, "notes": notes,
            "sections_kb": {k: round(v / 1024) for k, v in sorted(secs.items(), key=lambda kv: -kv[1])[:12]}}


def archived_app(archive):
    """The app an archive ships: the one its Info.plist names, else the first by name."""
    products = os.path.join(archive, "Products")
    try:
        with open(os.path.join(archive, "Info.plist"), "rb") as f:
            named = plistlib.load(f)["ApplicationProperties"]["ApplicationPath"]
        if os.path.isdir(os.path.join(products, named)):
            return os.path.join(products, named)
    except (OSError, KeyError, TypeError, plistlib.InvalidFileException):
        pass
    apps = sorted(glob.glob(os.path.join(glob.escape(products), "Applications", "*.app")))
    return apps[0] if apps else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("app", help="a .app bundle or an .xcarchive")
    ap.add_argument("--dsyms", help="folder of .dSYM bundles (default: the archive's dSYMs, or beside the app)")
    ap.add_argument("--root", default=os.getcwd(), help="project folder, to shorten source paths (default: cwd)")
    ap.add_argument("--top", type=int, default=8, help="folders to list per binary")
    ap.add_argument("--min-binary-mb", type=float, default=1.0, help="binaries smaller than this aren't split")
    args = ap.parse_args()

    app, dsyms = os.path.abspath(args.app.rstrip("/")), args.dsyms
    if app.endswith(".xcarchive"):
        dsyms = dsyms or os.path.join(app, "dSYMs")
        app = archived_app(app)
        if not app:
            sys.exit("No .app in that archive.")
    dsyms = dsyms or os.path.dirname(app)
    root = os.path.realpath(args.root)

    kinds, binaries, total = collections.Counter(), [], 0
    for folder, _, names in os.walk(app):
        for n in names:
            p = os.path.join(folder, n)
            if os.path.islink(p):
                continue
            size, rel = os.path.getsize(p), os.path.relpath(p, app)
            total += size
            if is_macho(p) and size >= args.min_binary_mb * MB and not rel.startswith(("PlugIns/", "Extensions/")):
                binaries.append((size, p, n))
            elif is_macho(p) and kind_of(rel) != "Extensions":
                kinds["Small binaries"] += size
            else:
                kinds[kind_of(rel)] += size
    binaries.sort(reverse=True)

    with tempfile.TemporaryDirectory() as tmp:
        z = os.path.join(tmp, "app.zip")
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
            for folder, _, names in os.walk(app):
                for n in names:
                    p = os.path.join(folder, n)
                    if not os.path.islink(p):
                        zf.write(p, os.path.relpath(p, app))
        zipped = os.path.getsize(z)

    code = sum(s for s, _, _ in binaries) + kinds["Extensions"] + kinds["Small binaries"]
    bundle = [{"label": n, "mb": mb(s), "kind": "code"} for s, _, n in binaries]
    small = 0
    for label in ("Extensions", "Small binaries"):
        v = kinds.pop(label, 0)
        if v > 0.05 * MB:
            bundle.append({"label": label, "mb": mb(v), "kind": "code"})
        else:
            small += v  # too small to draw: counted in "Other"
    for label, v in kinds.most_common():
        if v < 0.005 * total or label == "Other":
            small += v
        else:
            bundle.append({"label": label, "mb": mb(v), "kind": "resource"})
    if small > 0.05 * MB:
        bundle.append({"label": "Other", "mb": mb(small), "kind": "resource"})

    json.dump({
        "app": os.path.basename(app)[:-4],
        "tiles": [
            {"label": "Installed size", "value": f"{mb(total)} MB"},
            {"label": "Compiled code", "value": f"{round(100 * code / total)}%"},
            {"label": "Zipped (before encryption)", "value": f"{mb(zipped)} MB"},
        ],
        "bundle": bundle,
        "binaries": [binary_report(p, n, dsyms, root, args.top) for _, p, n in binaries],
    }, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
