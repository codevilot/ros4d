import os, signal, subprocess, sys
p = subprocess.Popen(sys.argv[1:], start_new_session=True)
def stop(sig):
    try:
        os.killpg(p.pid, sig)
    except ProcessLookupError:
        pass
try:
    try:
        code = p.wait(timeout=int(os.getenv("AUDIT_TIMEOUT","7")))
    except subprocess.TimeoutExpired:
        stop(signal.SIGINT)
        code = 124
finally:
    stop(signal.SIGTERM)
    try:
        p.wait(2)
    except subprocess.TimeoutExpired:
        stop(signal.SIGKILL)
        p.wait()
sys.exit(code)
