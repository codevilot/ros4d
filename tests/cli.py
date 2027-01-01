"""Regression checks with no shell utilities or ROS installation on PATH."""
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

bundle = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as tmp:
    env = {"HOME": tmp, "PATH": "/nonexistent"}

    def call(name, *args, status=0):
        result = subprocess.run([bundle / name, *args], env=env, capture_output=True,
                                text=True, timeout=10)
        if result.returncode != status:
            raise RuntimeError(f"{args}: {result.returncode} {result.stderr}")
        return result.stdout

    assert call("rosd", "--version") == call("ros4d", "--version")
    assert "ros4d_examples" in call("ros4d", "pkg", "list").splitlines()
    assert call("ros4d", "pkg", "executables", "ros4d_examples").strip() == "ros4d_examples probe"
    call("ros4d", "pkg", "executables", "missing_pkg", status=2)
    call("fallback/ros2", "context", "add", "demo", "--domain", "93")
    call("ros4d", "use", "demo")
    (Path(tmp) / ".config/ros4d").rename(Path(tmp) / ".config/rosd")
    assert "demo" in call("ros4d", "context", "list")
    assert call("fallback/ros2", "context", "list") == call("ros4d", "context", "list")
    assert "PASS start" in call("ros4d", "run", "probe")
    assert not (bundle / "ross").is_symlink()
    assert "PASS start=46" in call("fallback/ros2", "run", "ros4d_examples", "probe",
                                   "--ros-args", "-p", "start:=46")
    call("ros4d", "run", "demo_nodes_cpp", "probe", status=2)
    for args in [
        ["../run"], ["probe", "--domain", "233"],
        ["probe", "--tag", "robot", "--rmw", "fast"],
        ["probe", "--dds-xml", "<CycloneDDS>"],
        ["probe", "--tag", "a", "--tag", "b"],
    ]:
        call("ros4d", "run", *args, status=2)

    # A malformed event must be rejected before even the first node starts.
    invalid = Path(tmp) / "invalid.ros4d"
    invalid.mkdir()
    for n in (1, 2):
        (invalid / f"{n:06}.argv").write_bytes(b"probe\0")
    for record in ("", "2 boot 1 0 0 0", "2 start 0 0 0 0", "2 exit 2 0 0 0",
                   "2 exit 1 -1 0 0", "2 start 1 0 -2 0"):
        (invalid / "events").write_text("1 boot 0 0 0 0\n" + record)
        assert "PASS" not in call("ros4d", "launch", invalid, status=2)
    (invalid / "000002.argv").rename(invalid / "000003.argv")
    (invalid / "events").write_text("1 boot 0 0 0 0\n3 exit 2 0 0 0\n")
    assert "PASS" not in call("ros4d", "launch", invalid, status=2)

    plan = Path(tmp) / "cancel.ross"
    plan.mkdir()
    (plan / "000001.argv").write_bytes(b"timer_lambda\0")
    with subprocess.Popen([bundle / "ros4d", "launch", plan], env=env) as runner:
        try:
            children = Path(f"/proc/{runner.pid}/task/{runner.pid}/children")
            for _ in range(100):
                pids = children.read_text().split()
                if pids:
                    break
                time.sleep(0.02)
            assert pids
            runner.terminate()
            assert runner.wait(timeout=5) == 128 + signal.SIGTERM
            assert all(not Path("/proc", pid).exists() for pid in pids)
        finally:
            if runner.poll() is None:
                runner.kill()
