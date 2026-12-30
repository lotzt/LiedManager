"""FTP-Upload von remote.php: Ablauf gegen einen Dummy-Server (ohne Netzwerk)."""
import ftplib

import pytest

from services import site_upload


class FakeFTP:
    instances = []

    def __init__(self, timeout=None):
        self.cwd_path, self.files, self.dirs, self.calls = [], {}, {"steuerung"}, []
        self.fail_login = False
        FakeFTP.instances.append(self)

    def connect(self, host, port):
        self.calls.append(("connect", host, port))

    def login(self, user, password):
        if self.fail_login:
            raise ftplib.error_perm("530 Login incorrect")

    def prot_p(self):
        self.calls.append(("prot_p",))

    def cwd(self, name):
        if name not in self.dirs:
            raise ftplib.error_perm("550 no such dir")
        self.cwd_path.append(name)

    def mkd(self, name):
        self.dirs.add(name)

    def storbinary(self, cmd, handle):
        self.files[cmd.split(" ", 1)[1]] = handle.read()

    def size(self, name):
        return len(self.files[name])

    def delete(self, name):
        if name not in self.files:
            raise ftplib.error_perm("550")
        del self.files[name]

    def rename(self, old, new):
        self.files[new] = self.files.pop(old)

    def quit(self):
        pass

    def close(self):
        pass


@pytest.fixture
def fake(monkeypatch):
    FakeFTP.instances.clear()
    monkeypatch.setattr(site_upload.ftplib, "FTP_TLS", FakeFTP)
    return FakeFTP


def test_split_host_and_folder():
    assert site_upload.split_host("ftps://ftp.x.de:2121/abc") == ("ftp.x.de", 2121)
    assert site_upload.split_host("ftp.x.de") == ("ftp.x.de", 21)
    assert site_upload.clean_folder("/steuerung/") == ["steuerung"]
    assert site_upload.clean_folder("") == []


def test_upload_replaces_file_and_encrypts(fake, tmp_path):
    local = tmp_path / "remote.php"
    local.write_bytes(b"<?php echo 1;")
    msg = site_upload.upload("ftp.x.de", "u", "p", "steuerung", local)
    server = fake.instances[0]
    assert "hochgeladen" in msg
    assert server.files == {"remote.php": b"<?php echo 1;"}      # Hilfsdatei ist umbenannt
    assert ("prot_p",) in server.calls


def test_upload_errors(fake, tmp_path):
    local = tmp_path / "remote.php"
    local.write_bytes(b"x")
    with pytest.raises(site_upload.UploadError):
        site_upload.upload("", "u", "p", "", local)
    with pytest.raises(site_upload.UploadError):
        site_upload.upload("h", "u", "p", "", tmp_path / "gibtsnicht.php")
    orig = FakeFTP.login
    FakeFTP.login = lambda self, u, p: (_ for _ in ()).throw(ftplib.error_perm("530"))
    try:
        with pytest.raises(site_upload.UploadError, match="Anmeldung"):
            site_upload.upload("h", "u", "p", "", local)
    finally:
        FakeFTP.login = orig
