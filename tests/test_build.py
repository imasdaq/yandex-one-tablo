import json
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import build


class BuildTests(unittest.TestCase):
    def test_shortcut(self):
        data = build.shortcut()
        self.assertEqual(data[:4], b"L\0\0\0")
        self.assertEqual(data[4:20].hex(), "0114020000000000c000000000000046")
        self.assertEqual(struct.unpack_from("<I", data, 20)[0], 0xB7)
        start = 78 + struct.unpack_from("<H", data, 76)[0]
        base = start + struct.unpack_from("<I", data, start + 16)[0]
        self.assertEqual(data[base:].split(b"\0")[0].decode("ascii"), str(build.EXE))
        pos = start + struct.unpack_from("<I", data, start)[0]
        fields = []
        for _ in range(3):
            size = 2 * struct.unpack_from("<H", data, pos)[0]
            pos += 2
            fields.append(data[pos:pos + size].decode("utf-16le"))
            pos += size
        self.assertEqual(fields[1], str(build.EXE.parent))
        self.assertEqual(fields[2], "--disable-features=NtpToTabMigration")
        self.assertEqual(data[pos:], b"\0" * 4)

    def test_repeatable_archives(self):
        with TemporaryDirectory() as d, patch.object(build, "OUT", Path(d)):
            build.main()
            first = {p.name: p.read_bytes() for p in Path(d).iterdir()}
            build.main()
            self.assertEqual(first, {p.name: p.read_bytes() for p in Path(d).iterdir()})
            with ZipFile(Path(d) / "Yandex-One-Tablo.zip") as z:
                self.assertEqual(len(z.namelist()), 2)
                self.assertEqual(z.read("Яндекс — одно Табло.lnk"), build.shortcut())
            with ZipFile(next(Path(d).glob("OneTabPlus-*.zip"))) as z:
                m = json.loads(z.read("manifest.json"))
                self.assertEqual(m["permissions"], ["tabs"])
                for key in [m["background"]["service_worker"], m["options_page"], *m["icons"].values()]:
                    self.assertIn(key, z.namelist())


if __name__ == "__main__":
    unittest.main()
