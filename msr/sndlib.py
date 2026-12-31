"""Download and parsing of SNDlib network files in native format."""

import io
import os
import re
import urllib.request
import zipfile

ARCHIVE_URLS = (
    "https://sndlib.put.poznan.pl/download/sndlib-networks-native.zip",
    "http://sndlib.zib.de/download/sndlib-networks-native.zip",
)
FILE_URLS = (
    "https://sndlib.put.poznan.pl/download/sndlib-networks-native/{name}.txt",
    "https://sndlib.put.poznan.pl/networks/{name}/{name}.txt",
)
LINE_PATTERN = re.compile(r"^\s*(\S+)\s*\(\s*(\S+)\s+(\S+)\s*\)\s*(.*)$")


def network_path(data_dir, name):
    """Return the path of the native file of a network."""
    return os.path.join(data_dir, name + ".txt")


def missing_networks(data_dir, names):
    """Return the networks whose native file is not yet in data_dir."""
    return [name for name in names if not os.path.exists(network_path(data_dir, name))]


def _download_archive(url, data_dir, names):
    raw = urllib.request.urlopen(url, timeout=60).read()
    archive = zipfile.ZipFile(io.BytesIO(raw))
    for member in archive.namelist():
        base = os.path.basename(member)
        if base.endswith(".txt") and base[:-4] in names:
            with open(os.path.join(data_dir, base), "wb") as handle:
                handle.write(archive.read(member))


def _download_single(name, data_dir):
    for template in FILE_URLS:
        try:
            raw = urllib.request.urlopen(template.format(name=name), timeout=60).read()
        except OSError:
            continue
        if b"NODES" in raw and b"DEMANDS" in raw:
            with open(network_path(data_dir, name), "wb") as handle:
                handle.write(raw)
            return True
    return False


def download_networks(data_dir, names, log=print):
    """Download the native files of the given networks into data_dir.

    The full SNDlib archive is tried first; networks that are still
    missing afterwards are downloaded one by one. The function returns
    the list of networks that could not be obtained.
    """
    os.makedirs(data_dir, exist_ok=True)
    needed = missing_networks(data_dir, names)
    if not needed:
        return []
    for url in ARCHIVE_URLS:
        try:
            log("downloading " + url)
            _download_archive(url, data_dir, needed)
            break
        except (OSError, zipfile.BadZipFile) as error:
            log("download failed: %s" % error)
    for name in missing_networks(data_dir, names):
        _download_single(name, data_dir)
    return missing_networks(data_dir, names)


def _section(text, name):
    match = re.search(r"^\s*" + name + r"\s*\((.*?)^\s*\)", text, re.S | re.M)
    if match is None:
        return ""
    return match.group(1)


def parse_network(path):
    """Read a native SNDlib file.

    Returns the list of node names, the sorted list of undirected links
    as name pairs, and a dictionary that maps (source, target) to the
    total demand value.
    """
    with open(path, encoding="utf-8", errors="replace") as handle:
        text = handle.read()

    nodes = []
    for line in _section(text, "NODES").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            nodes.append(line.split()[0])

    links = set()
    for line in _section(text, "LINKS").splitlines():
        match = LINE_PATTERN.match(line)
        if match is None:
            continue
        u, v = match.group(2), match.group(3)
        if u != v:
            links.add(tuple(sorted((u, v))))

    demands = {}
    for line in _section(text, "DEMANDS").splitlines():
        match = LINE_PATTERN.match(line)
        if match is None:
            continue
        source, target = match.group(2), match.group(3)
        value = float(match.group(4).split()[1])
        if source != target and value > 0:
            key = (source, target)
            demands[key] = demands.get(key, 0.0) + value

    if not nodes or not links or not demands:
        raise ValueError("cannot parse " + path)
    return nodes, sorted(links), demands
