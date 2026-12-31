"""Compare the on-disk size of two ZIP-based builds without unpacking them."""
import argparse
import hashlib
from collections import defaultdict
import json
import sys
from pathlib import Path
from zipfile import BadZipFile, ZipFile


def scan(path):
    entries = {}
    with ZipFile(path) as archive:
        for item in archive.infolist():
            if item.is_dir():
                continue
            if item.filename in entries:
                raise ValueError(f"Duplicate archive path in {path.name}")
            entries[item.filename] = item.compress_size
    return path.name, path.stat().st_size, entries


def duplicate_assets(path, budget=512 * 1024 * 1024):
    """Inspect only nonempty size collisions in the candidate, without extracting."""
    sizes = defaultdict(list)
    groups = defaultdict(list)
    with ZipFile(path) as archive:
        for info in archive.infolist():
            if not info.is_dir() and info.file_size:
                sizes[info.file_size].append(info)
        for size, items in sizes.items():
            if len(items) < 2:
                continue
            budget -= size * len(items)
            if budget < 0:
                raise ValueError("Duplicate scan exceeds 512 MiB. Retry without --duplicates.")
            for info in items:
                digest = hashlib.sha256()
                with archive.open(info) as stream:
                    for chunk in iter(lambda: stream.read(65536), b""):
                        digest.update(chunk)
                groups[size, digest.digest()].append(info.filename)
    return [dict(bytes_each=size, paths=sorted(paths))
            for (size, _), paths in sorted(groups.items(), reverse=True) if len(paths) > 1]


def compare(before, after):
    left, old_size, old = before
    right, new_size, new = after
    rows = []
    for name in sorted(old.keys() | new.keys()):
        a, b = old.get(name), new.get(name)
        delta = (b or 0) - (a or 0)
        if a == b:
            continue
        status = "added" if a is None else "removed" if b is None else "resized"
        rows.append(dict(path=name, before=a, after=b, delta=delta, status=status))
    rows.sort(key=lambda r: -abs(r["delta"]))
    growth = new_size - old_size
    return dict(left=left, right=right, before=old_size, after=new_size,
                delta=growth, overhead=growth-sum(r["delta"] for r in rows), rows=rows)


def demo():
    old = {"assets/worlds/harbor.pck": 12, "lib/arm64-v8a/libgame.so": 24,
           "assets/audio/menu.wav": 6, "classes.dex": 4, "assets/ui/atlas.webp": 2}
    new = {"assets/worlds/harbor.pck": 21, "lib/arm64-v8a/libgame.so": 25,
           "assets/audio/menu.ogg": 1, "classes.dex": 4, "assets/ui/atlas.webp": 1.5,
           "assets/cinematics/intro.webm": 4}
    def build(version, files):
        sizes = {k: int(v * 2**20) for k, v in files.items()}
        return version + ".apk", sum(sizes.values()) + 16384, sizes
    return compare(build("harbor-1.2", old), build("harbor-1.3", new))


def render(result):
    template = Path(__file__).with_name("report.html").read_text(encoding="utf8")
    data = json.dumps(result).replace("<", r"\u003c")
    return template.replace("/*DATA*/null", data)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("builds", nargs="*", type=Path, metavar="BUILD")
    p.add_argument("--demo", action="store_true")
    p.add_argument("--html", type=Path, help="create a new offline report")
    p.add_argument("--json", action="store_true", help="write results in bytes to stdout")
    p.add_argument("--max-growth", type=int, metavar="BYTES", help="exit 1 if growth exceeds this limit")
    p.add_argument("--duplicates", action="store_true", help="check the new archive for duplicate contents")
    args = p.parse_args(argv)
    if args.demo and args.duplicates:
        p.error("--duplicates requires real builds")
    if len(args.builds) != (0 if args.demo else 2):
        p.error("provide OLD NEW or --demo")
    try:
        result = demo() if args.demo else compare(*(scan(f) for f in args.builds))
        if args.duplicates:
            result["duplicates"] = duplicate_assets(args.builds[1])
        if args.html:
            page = render(result)
            with args.html.open("x", encoding="utf8") as out:
                out.write(page)
    except (OSError, BadZipFile, ValueError, RuntimeError) as error:
        p.error(str(error))
    if args.json:
        print(json.dumps(result))
    else:
        print(f"Archive change {result['delta']:+,} bytes")
        for r in result["rows"][:10]:
            print(f"{r['delta']:+14,}  {ascii(r['path'])}")
        print(f"{result['overhead']:+14,}  Archive overhead")
        if args.duplicates:
            print("Duplicate groups:", len(result["duplicates"]))
            for group in result["duplicates"]:
                print(group["bytes_each"], "bytes each", ascii(group["paths"]))
    return int(args.max_growth is not None and result["delta"] > args.max_growth)


if __name__ == "__main__":
    sys.exit(main())
