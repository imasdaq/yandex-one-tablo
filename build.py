"""Build a Windows shortcut and the optional extension. Python 3.9+, no dependencies."""
import hashlib
import json
import struct
import zipfile
from pathlib import Path, PureWindowsPath

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "dist"
EXE = PureWindowsPath(r"C:\Program Files\Yandex\YandexBrowser\Application\browser.exe")
ARG = "--disable-features=NtpToTabMigration"


def unicode_field(value):
    raw = value.encode("utf-16le")
    return struct.pack("<H", len(raw) // 2) + raw


def item_id_list():
    """Build the shell path from names only, without local NTFS file IDs."""
    computer = bytes.fromhex("14001f50e04fd020ea3a6910a2d808002b30309d")
    drive = b"\x19\0/" + EXE.anchor.encode("ascii").ljust(22, b"\0")
    items = [computer, drive]
    for name in EXE.parts[1:]:
        directory = name != EXE.name
        raw = name.encode("ascii") + b"\0"
        raw += b"\0" * (len(raw) % 2)
        body = struct.pack("<BBIIH", 0x31 if directory else 0x32, 0, 0, 0,
                           0x10 if directory else 0x20) + raw
        items.append(struct.pack("<H", 2 + len(body)) + body)
    path = b"".join(items) + b"\0\0"
    return struct.pack("<H", len(path)) + path


def shortcut():
    """MS-SHLLINK with a fixed local target. No tracker, host ID, or user path."""
    # HasLinkTargetIDList, HasLinkInfo, HasName, HasWorkingDir, HasArguments, IsUnicode.
    header = struct.pack(
        "<I16sIIQQQIiIHHII",
        76, bytes.fromhex("0114020000000000c000000000000046"),
        0xB7, 0x20, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0,
    )
    # Fixed drive, unspecified serial number and empty volume label.
    volume = struct.pack("<IIII", 17, 3, 0, 16) + b"\0"
    path = str(EXE).encode("ascii") + b"\0"
    offset = 28 + len(volume)
    info = struct.pack(
        "<7I", offset + len(path) + 1, 28, 1, 28, offset, 0, offset + len(path)
    ) + volume + path + b"\0"
    fields = ["Яндекс Браузер · Одно Табло", str(EXE.parent), ARG]
    return header + item_id_list() + info + b"".join(map(unicode_field, fields)) + b"\0" * 4


def archive(name, entries):
    path = OUT / name
    with zipfile.ZipFile(path, "w") as z:
        for key, data in sorted(entries.items()):
            item = zipfile.ZipInfo(key, date_time=(2026, 1, 1, 0, 0, 0))
            item.create_system = 0
            item.external_attr = 32
            z.writestr(item, data, compress_type=zipfile.ZIP_STORED)
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        assert {key: z.read(key) for key in z.namelist()} == entries
    return hashlib.sha256(path.read_bytes()).hexdigest() + "  " + name


def main():
    OUT.mkdir(exist_ok=True)
    manual = (ROOT / "docs" / "start.txt").read_text(encoding="utf-8-sig")
    sums = [archive("Yandex-One-Tablo.zip", {
        "Яндекс — одно Табло.lnk": shortcut(),
        "Инструкция.txt": manual.replace("\n", "\r\n").encode("utf-8-sig"),
    })]
    folder = ROOT / "extension"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    files = ["manifest.json", "worker.js", "draft.html", "draft.css", "draft.js",
             "README.txt", *manifest["icons"].values()]
    version = manifest["version"]
    sums.append(archive(f"OneTabPlus-Yandex-{version}.zip", {
        key: (folder / key).read_bytes() for key in files
    }))
    with (OUT / "SHA256SUMS.txt").open("w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(sums) + "\n")
    print("\n".join(sums))


if __name__ == "__main__":
    main()
