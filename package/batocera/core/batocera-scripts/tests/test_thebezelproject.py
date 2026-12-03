"""Run with python3 on a system with Bash 4+, curl, jq and the Batocera shell utilities."""
import hashlib
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


INSTALLER = Path(__file__).resolve().parents[1] / "scripts/batocera-es-thebezelproject"
GAME = "/repo/raw/master/retroarch/overlay/GameBezels/Game/Example%20%28USA%29.png"
SYSTEM = "/repo/raw/master/retroarch/overlay/System.png"
PNG = b"fixture artwork"
INDEX = f"{hashlib.md5(PNG).hexdigest()} Example (USA).png\n".encode()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = self.server.files.get(self.path)
        if body is None:
            self.send_error(404)
            return
        if body == b"timeout":
            time.sleep(2)
            return
        self.send_response(200)
        length = len(body) + (10 if body == b"truncated" else 0)
        self.send_header("Content-Length", str(length))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class InstallerTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.log = self.root / "system/logs/thebezelproject.log"
        self.log.parent.mkdir(parents=True)
        self.decoration = self.root / "decorations"
        self.decoration.mkdir()
        for system in ("nds", "snes"):
            roms = self.root / "roms" / system
            roms.mkdir(parents=True)
            (roms / "Example (USA).zip").touch()
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}"
        systems = "".join(f"{s} {url}/repo Game System.png\n" for s in ("nds", "snes"))
        self.files = server.files = {
            "/tbp_systems.txt": systems.encode(),
            "/thebezelproject/tbp_nds.txt": INDEX,
            "/thebezelproject/tbp_snes.txt": INDEX,
            "/thebezelproject/default.png": PNG,
            "/thebezelproject/default.info": b"info",
            SYSTEM: PNG,
            GAME: PNG,
        }
        # Exercise the normal CLI, with isolated data and short network timeouts.
        self.installer = self.root / "installer"
        self.installer.write_text(INSTALLER.read_text().replace("/userdata", str(self.root))
                                  .replace("https://updates.batocera.org", url)
                                  .replace("--retry 2", "--retry 0").replace("--max-time 60", "--max-time 1"))

    def invoke(self, *args, status=1, messages=()):
        self.log.write_text("")
        run = subprocess.run(["bash", str(self.installer), *args], capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, status, run.stdout + run.stderr)
        for message in messages:
            self.assertIn(message, run.stdout)
            self.assertIn(message, self.log.read_text())
        return run.stdout

    def test_catalog_causes(self):
        for body, reason in ((None, "404"), (b"timeout", "(28)"), (b"truncated", "(18)"),
                             (b"", "empty response"), (b"<html>error</html>", "malformed entry on line 1")):
            with self.subTest(reason=reason):
                self.files["/tbp_systems.txt"] = body
                self.invoke("install", "nds", messages=("Systems catalog", "/tbp_systems.txt", reason))
        override = self.root / "system/tbp_systems.txt"
        override.touch()
        self.invoke("list", messages=("local override", str(override), "empty"))
        override.write_text("# Only a comment\n")
        self.invoke("list", messages=(str(override), "no entries"))

    def test_index_failure_then_successful_system(self):
        del self.files["/thebezelproject/tbp_nds.txt"]
        self.invoke("install", "all", messages=("[nds] Game bezel index", "tbp_nds.txt", "404",
                                               "installation failed for: nds."))
        self.assertEqual((self.decoration / "thebezelproject/games/snes/Example (USA).png").read_bytes(), PNG)
        self.files["/thebezelproject/tbp_nds.txt"] = b"not an index entry\n"
        self.invoke("install", "nds", messages=("[nds] Game bezel index", "malformed entry on line 1"))
        self.invoke("install", "unknown", messages=("no entry in the systems catalog", "/tbp_systems.txt"))

    def test_failed_updates_preserve_installed_files(self):
        self.invoke("install", "nds", status=0)
        root = self.decoration / "thebezelproject"
        game = root / "games/nds/Example (USA).png"
        target = self.root / "linked artwork.png"
        game.rename(target)
        game.symlink_to(target)
        target.write_bytes(b"previous version")
        self.files[GAME] = b"wrong content"
        self.files[SYSTEM] = b"truncated"
        self.files["/thebezelproject/default.png"] = None
        self.files["/thebezelproject/default.info"] = b""
        self.invoke("install", "nds", messages=("Game bezel 'Example (USA)'", "checksum mismatch",
                                              "System bezel 'System.png'", "(18)", "404", "empty response",
                                              "Installed or updated 0 game bezel(s)", "4 artwork file(s) failed"))
        self.assertEqual(game.read_bytes(), b"previous version")
        self.assertEqual((root / "systems/nds.png").read_bytes(), PNG)
        self.assertEqual((root / "default.png").read_bytes(), PNG)
        self.assertEqual((root / "default.info").read_bytes(), b"info")
        self.assertFalse(list(root.rglob(".tbp.*")))
        self.files.update({GAME: PNG, SYSTEM: PNG, "/thebezelproject/default.png": PNG,
                           "/thebezelproject/default.info": b"info"})
        self.invoke("install", "nds", status=0)
        self.assertEqual(game.read_bytes(), PNG)
        self.assertTrue(game.is_symlink())
        (self.root / "roms/nds/No match.zip").touch()
        self.invoke("install", "nds", "--show-unmatched", status=0)
        self.assertIn("1 unmatched ROM(s)", self.log.read_text())

    def test_failure_limit_is_per_system(self):
        nds = self.root / "roms/nds"
        entries = []
        for number in range(11):
            name = f"Missing {number}"
            (nds / f"{name}.zip").touch()
            entries.append(f"{hashlib.md5(PNG).hexdigest()} {name}.png\n")
        self.files["/thebezelproject/tbp_nds.txt"] = "".join(entries).encode()
        self.invoke("install", "all", messages=("[nds] Stopping after 10 failed downloads",
                                               "installation failed for: nds."))
        self.assertEqual((self.decoration / "thebezelproject/games/snes/Example (USA).png").read_bytes(), PNG)


if __name__ == "__main__":
    unittest.main()
