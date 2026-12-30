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

    call("fallback/ros2", "context", "add", "demo", "--domain", "93")
    call("rosd", "use", "demo")
    assert call("fallback/ros2", "context", "list") == call("rosd", "context", "list")
    assert "PASS start" in call("rosd", "run", "probe")
    assert not (bundle / "ross").is_symlink()
    assert "PASS start=46" in call("fallback/ros2", "run", "ros4d_examples", "probe",
                                   "--ros-args", "-p", "start:=46")
    call("rosd", "run", "demo_nodes_cpp", "probe", status=2)
    for args in [
        ["../run"], ["probe", "--domain", "233"],
        ["probe", "--tag", "robot", "--rmw", "fast"],
        ["probe", "--dds-xml", "<CycloneDDS>"],
        ["probe", "--tag", "a", "--tag", "b"],
    ]:
        call("rosd", "run", *args, status=2)

    # A malformed event must be rejected before even the first node starts.
    invalid = Path(tmp) / "invalid.rosd"
    invalid.mkdir()
    for n in (1, 2):
        (invalid / f"{n:06}.argv").write_bytes(b"probe\0")
    for record in ("", "2 boot 1 0 0 0", "2 start 0 0 0 0", "2 exit 2 0 0 0",
                   "2 exit 1 -1 0 0", "2 start 1 0 -2 0"):
        (invalid / "events").write_text("1 boot 0 0 0 0\n" + record)
        assert "PASS" not in call("rosd", "launch", invalid, status=2)
    (invalid / "000002.argv").rename(invalid / "000003.argv")
    (invalid / "events").write_text("1 boot 0 0 0 0\n3 exit 2 0 0 0\n")
    assert "PASS" not in call("rosd", "launch", invalid, status=2)

    plan = Path(tmp) / "cancel.ross"
    plan.mkdir()
    (plan / "000001.argv").write_bytes(b"timer_lambda\0")
    with subprocess.Popen([bundle / "rosd", "launch", plan], env=env) as runner:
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
