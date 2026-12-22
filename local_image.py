"""Alternative image build for local act runs without a Docker daemon."""
import subprocess
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as tmp:
    layer = Path(tmp) / "layer.tar"
    with tarfile.open(layer, "w") as out:
        for name in ("app.py", "traffic.py"):
            item = out.gettarinfo(name, arcname="srv/" + name)
            item.mode = 0o644
            with open(name, "rb") as src:
                out.addfile(item, src)
    subprocess.run(["crane", "mutate", "python:3.12-slim", "--platform", "linux/amd64",
                    "--append", str(layer), "--cmd", "python,app.py", "--workdir", "/srv",
                    "--user", "10001:10001", "--env", "HOST=0.0.0.0",
                    "--env", "PYTHONUNBUFFERED=1", "--env", "PYTHONUTF8=1",
                    "--exposed-ports", "8000", "--tag", "pacelab:local",
                    "--output", "pacelab.tar"], check=True)
subprocess.run(["crane", "validate", "--tarball", "pacelab.tar"], check=True)
print("Validated pacelab.tar (linux/amd64) for Ali Yasar")
