import hashlib
import io
from pathlib import Path
import tempfile
import subprocess
import unittest
from unittest.mock import patch

import install_media as media
import portable_vm as vm


class Installer(unittest.TestCase):
    def test_windows_cli(self):
        text = """Supported guest OS types:
ID / Description: Debian -- Debian (32-bit)
ID / Description: Debian_64 -- Debian (64-bit)
ID / Description: Debian_arm64 -- Debian (ARM 64-bit)"""
        with patch.object(vm, "choose", side_effect=[0, 0, 1, 0]), patch.object(vm, "run", return_value=text):
            self.assertEqual(vm.profile(False), ("Debian_64", "Debian", None))
        self.assertEqual(vm.profiles(text, True), [("Debian_arm64", "Debian (ARM 64-bit)")])

    def test_release_order(self):
        html = ''.join(f'<a href="{v}/">' for v in ("24.04", "26.04", "26.10", "28.04-beta"))
        self.assertEqual(media.versions("Ubuntu", html), ["26.04", "24.04", "26.10"])
        self.assertGreater(media.numbers("26.04.1-server-amd64"), media.numbers("26.04-server-amd64"))

    def test_leap_listing(self):
        listing = r'{"data":[{"name":"16.1\/"},{"name":"16.0\/"},{"name":"15.6\/"}]}'
        self.assertEqual(media.versions("openSUSE", listing), ["16.1", "16.0"])

    def test_debian(self):
        iso = "debian-13.8.0-amd64-netinst.iso"
        pages = ['href="13.8.0/" href="13.8.0-live/"', 'href="12.2.0/"',
                 f'href="{iso}" href="SHA256SUMS" href="debian-13.8.0-arm64-netinst.iso"',
                 "a"*64 + "  " + iso]
        with patch.object(media, "page", side_effect=pages), patch.object(media, "choose", return_value=0):
            url, digest = media.discover("Debian", False)
        self.assertEqual(url, "https://cdimage.debian.org/debian-cd/13.8.0/amd64/iso-cd/" + iso)
        self.assertEqual(digest, "a"*64)

    def test_hash_formats(self):
        digest = "b"*64
        self.assertEqual(media.checksum(f"SHA256 (file.iso) = {digest}", "file.iso"), digest)
        self.assertEqual(media.checksum(f"{digest} *file.iso", "file.iso"), digest)
        self.assertFalse(media.checksum(f"{digest} *file.iso.old", "file.iso"))

    def test_download(self):
        url = "https://example.org/example.iso"
        digest = hashlib.sha256(b"test").hexdigest()
        def fake(data):
            response = io.BytesIO(data)
            response.headers = {}
            return response
        with tempfile.TemporaryDirectory() as folder, patch.object(media, "ask", return_value=folder), \
                patch.object(media, "confirm", return_value=False) as approve, \
                patch.object(media, "open_https", side_effect=[fake(b"bad"), fake(b"test")]) as fetch:
            with self.assertRaises(ValueError):
                media.download(url, digest)
            fetch.assert_not_called()
            approve.return_value = True
            with self.assertRaisesRegex(ValueError, "mismatch"):
                media.download(url, digest)
            self.assertFalse(list(Path(folder).iterdir()))
            result = media.download(url, digest)
            self.assertEqual(result.read_bytes(), b"test")
            self.assertEqual(media.download(url, digest), result)
            with self.assertRaises(ValueError):
                media.download(url, "f"*64)
            self.assertEqual(result.read_bytes(), b"test")
            self.assertEqual(fetch.call_count, 2)

    def test_content_length(self):
        digest = hashlib.sha256(b"test").hexdigest()
        with patch.object(media, "download_progress") as progress:
            media.transfer(io.BytesIO(b"test"), digest, io.BytesIO(), 10, 4)
            progress.assert_called_once_with(4)
            progress.return_value.assert_called_with(4, final=True)
            progress.reset_mock()
            with self.assertRaisesRegex(ValueError, "size mismatch"):
                media.transfer(io.BytesIO(b"test"), digest, io.BytesIO(), 10, 5)
            progress.return_value.assert_called_with(4)

    def test_unattended(self):
        for approval in (True, False):
            with patch.object(vm, "confirm", return_value=approval), patch.object(vm, "run") as run:
                vm.unattended(["unattended", "install", "id", "--user-password-file=stdin"], "fixture1", "fixture2")
                self.assertEqual(run.call_count, 1 + int(approval))
                self.assertIn("--dry-run", run.call_args_list[0].args)
                if approval:
                    self.assertIn("--start-vm=headless", run.call_args.args)
                args = run.call_args.args
                self.assertNotIn("fixture", " ".join(args))
                path = next(x.split("=", 1)[1] for x in args if x.startswith("--admin-password-file="))
                self.assertFalse(Path(path).exists())

    def test_decline_creation(self):
        with tempfile.TemporaryDirectory() as folder:
            iso = Path(folder) / "test.iso"
            iso.write_bytes(b"test")
            with patch.object(vm, "profile", return_value=("Debian_64", "Debian", ("url", "digest"))), \
                    patch.object(vm, "choose", return_value=0), patch.object(vm, "machines", return_value={}), \
                    patch.object(media, "download", return_value=iso), patch("sys.stdin.isatty", return_value=True), \
                    patch.object(vm.platform, "machine", return_value="AMD64"), \
                    patch.object(vm, "password_prompt", side_effect=["one", "two"]), \
                    patch.object(vm, "input", return_value=""), patch.object(vm, "confirm", side_effect=[True, False]), \
                    patch.object(vm, "run", return_value="7.2.22") as run, patch.object(vm, "detect_installer") as detect:
                with self.assertRaisesRegex(ValueError, "Cancelled"):
                    vm.create()
                run.assert_called_once_with("--version")
                detect.assert_called_once_with(iso, "Debian_64")

    @patch.object(vm, "binary", return_value="VBoxManage")
    @patch.object(vm.subprocess, "run")
    def test_partial_ubuntu_detection(self, run, binary):
        output = 'OSTypeId="Ubuntu25_64"\nOSVersion="26.04.1 LTS"\nOSFlavor="Ubuntu-Server "\n'
        result = subprocess.CompletedProcess([], 1, output + 'IsInstallSupported="on"', "E_NOTIMPL DetectIsoOS()")
        run.return_value = result
        vm.detect_installer("test.iso", "Ubuntu_64")
        with self.assertRaises(ValueError):
            vm.detect_installer("test.iso", "Debian_64")
        result.stderr = "unrelated failure"
        with self.assertRaises(ValueError):
            vm.detect_installer("test.iso", "Ubuntu_64")
        result.stderr = "E_NOTIMPL DetectIsoOS()"
        for code in (0, 1):
            result.returncode = code
            result.stdout = output + 'IsInstallSupported="off"'
            with self.assertRaises(ValueError):
                vm.detect_installer("test.iso", "Ubuntu_64")
