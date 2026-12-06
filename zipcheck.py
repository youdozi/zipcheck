"""Check the entry list of a release ZIP archive."""

import argparse
import stat
import sys
import zipfile
from pathlib import PureWindowsPath


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        safe_message = "".join(
            char if char.isprintable() else ascii(char)[1:-1] for char in message
        )
        super().error(safe_message)


def strip_leading_dot_slashes(path):
    start = 0
    while path.startswith("./", start):
        start += 2
    return path[start:]


def relative_file_path(value):
    path = strip_leading_dot_slashes(value)
    if PureWindowsPath(path).drive or any(part in ("", ".", "..") for part in path.split("/")):
        raise argparse.ArgumentTypeError(f"expected a relative file path: {ascii(value)}")
    return path


def read_entries(archive_path):
    paths = set()
    files = set()
    directories = set()
    with zipfile.ZipFile(archive_path) as archive:
        for entry in archive.infolist():
            name = entry.orig_filename
            paths.add(name)
            path = strip_leading_dot_slashes(name)
            unix_type = stat.S_IFMT(entry.external_attr >> 16) if entry.create_system == 3 else 0
            if name.endswith("/") or entry.external_attr & 0x10 or unix_type == stat.S_IFDIR:
                directories.add(path.removesuffix("/"))
            elif unix_type in (0, stat.S_IFREG):
                files.add(path)
    return paths, files, directories


def main(argv=None):
    parser = ArgumentParser(
        prog="zipcheck", description="Check a ZIP archive without extracting it."
    )
    parser.add_argument("archive", metavar="ZIP", help="ZIP archive to check")
    parser.add_argument(
        "--require",
        action="append",
        default=[],
        type=relative_file_path,
        metavar="PATH",
        help="require an exact relative file path (repeatable)",
    )
    parser.add_argument("--against", metavar="ZIP", help="compare paths with a baseline ZIP")
    args = parser.parse_args(argv)

    archive_path = args.archive
    try:
        paths, files, directories = read_entries(archive_path)
        if args.against is not None:
            archive_path = args.against
            baseline_paths, _, _ = read_entries(archive_path)
    except (OSError, zipfile.BadZipFile, UnicodeError, NotImplementedError, OverflowError) as error:
        print(
            f"error: cannot read ZIP {ascii(archive_path)}: {ascii(str(error))}",
            file=sys.stderr,
        )
        return 3

    required = set(args.require)
    violations = [(path, "required file is missing") for path in required - files]
    violations.extend(
        (path, "required path is both a file and a directory")
        for path in required & files & directories
    )
    for path in paths:
        components = path.split("/")
        if ".env" in components:
            violations.append((path, "contains a .env path component"))
        if ".git" in components:
            violations.append((path, "contains a .git path component"))

    for path, reason in sorted(violations):
        print(f"violation: {ascii(path)}: {reason}", file=sys.stderr)

    if args.against is not None:
        for path in sorted(paths - baseline_paths):
            print(f"added: {ascii(path)}")
        for path in sorted(baseline_paths - paths):
            print(f"removed: {ascii(path)}")

    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
