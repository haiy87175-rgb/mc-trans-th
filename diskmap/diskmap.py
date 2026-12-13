"""Generate a local, read-only storage report."""

import argparse
import hashlib
import json
import os
import shutil
import time
from collections import defaultdict
from pathlib import Path


def snapshot(folder, minimum, hash_files=False):
    root = Path(folder).resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(root)
    start = time.time()
    dirs, files, errors, duplicates = [], [], [], []
    types = defaultdict(lambda: [0, 0])
    candidates = defaultdict(list)
    skipped = 0

    def walk(path, depth):
        nonlocal skipped
        total = count = recent = direct = 0
        try:
            with os.scandir(path) as entries:
                for entry in entries:
                    try:
                        stat = entry.stat(follow_symlinks=False)
                        flags = getattr(stat, "st_file_attributes", 0)
                        if entry.is_symlink() or flags & (1024 | 4096):
                            skipped += 1
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            size, number, changed = walk(entry.path, depth + 1)
                            total += size
                            count += number
                            recent += changed
                        elif entry.is_file(follow_symlinks=False):
                            size = stat.st_size
                            total += size
                            direct += size
                            count += 1
                            if stat.st_mtime >= start - 604800:
                                recent += size
                            kind = Path(entry.name).suffix.lower() or "(无扩展名)"
                            types[kind][0] += size
                            types[kind][1] += 1
                            if size >= minimum:
                                files.append([entry.path, size, int(stat.st_mtime)])
                                if (
                                    hash_files
                                    and size
                                    and os.stat(
                                        entry.path, follow_symlinks=False
                                    ).st_nlink
                                    == 1
                                ):
                                    candidates[size].append(entry.path)
                    except OSError:
                        errors.append(entry.path)
        except OSError:
            errors.append(str(path))
        if depth:
            dirs.append([str(path), total, count, recent, direct, depth])
        return total, count, recent

    total, count, _ = walk(root, 0)
    for size, paths in candidates.items():
        if len(paths) < 2:
            continue
        by_digest = defaultdict(list)
        for name in paths:
            try:
                with open(name, "rb") as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                by_digest[digest].append(name)
            except OSError:
                errors.append(name)
        duplicates.extend(
            [size, names, digest]
            for digest, names in by_digest.items()
            if len(names) > 1
        )
    return dict(
        root=str(root),
        sep=os.sep,
        disk=shutil.disk_usage(root),
        time=time.strftime("%Y-%m-%d %H:%M", time.localtime(start)),
        dirs=dirs,
        files=files,
        errors=errors,
        links=skipped,
        dups=duplicates,
        types=[[key, *value] for key, value in types.items()],
        total=total,
        count=count,
        hashing=hash_files,
        minimum=minimum,
    )


def report(data):
    page = Path(__file__).with_name("template.html").read_text(encoding="utf8")
    return page.replace("%%DATA%%", json.dumps(data).replace("<", r"\u003c"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--min-mib", type=int, default=10)
    parser.add_argument("--duplicates", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("diskmap.html"))
    args = parser.parse_args()
    if args.min_mib < 0 or args.output.suffix.lower() != ".html":
        parser.error("Specify a non-negative threshold and an .html output.")
    page = report(snapshot(args.folder, args.min_mib * 2**20, args.duplicates))
    with args.output.open("x", encoding="utf8") as out:
        out.write(page)
    print(args.output.resolve())
