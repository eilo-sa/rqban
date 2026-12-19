"""Warm runner ("zygote") for the fetch / audit scripts (owner, 19 Dec 2026: the root fix of the timeouts).

Before: every minute, for every room, each script was started as a NEW Python process that imported everything again and
re-loaded the big Yemen place index (tens of seconds on the small server), only to throw it all away a minute later. With six
rooms the server spent most of its CPU on loading, and scripts ran past their time limits.

Now one warm process per room imports the shared modules (and loads the place index) ONCE. Each run of a script is a fork of
that warm process: a fresh, separate process (nothing one run does can leak into the next), with the script's own working
folder, arguments and environment, exactly as before, but without the loading.

Exactly-the-same-result guarantees:
  - the script itself is read and run from disk on every run (runpy), like `python3 script.py`
  - every file the warm process read while warming (control, kinds, place index, the module sources) is watched: if the content
    of any of them changes, the warm process exits and is started again, so no run ever sees an old copy of anything
  - the environment, the module search path and the working folder are the ones the old way used
  - if the warm process is missing, starting, or fails, the run is done the old way (a new Python process): nothing is skipped
Protocol (unix socket, one connection per run): runner sends one JSON line {script, cwd, out, nice}; the warm process answers
"pid N" when the run started, then "rc N" when it ended (negative = killed by that signal), or "restart" (it is going away).
"""
import os, sys, json, time, socket, select, hashlib, signal, threading, subprocess


# ======================================================================= the warm process (python3 zygote.py <sock> <warm> <mods...>)
def _serve(sock_path, warm, mods):
    import builtins, runpy, traceback
    if sys.path and os.path.abspath(sys.path[0]) == os.path.dirname(os.path.abspath(__file__)): sys.path.pop(0)   # this file's folder is not the scripts' path
    seen = set(); _open = builtins.open
    def _track(f, *a, **k):
        try: seen.add(os.path.abspath(os.fspath(f)))
        except Exception: pass
        return _open(f, *a, **k)
    builtins.open = _track
    for m in mods:
        try: __import__(m)
        except BaseException as e: print("zygote: preload %s failed: %s" % (m, type(e).__name__), flush=True)
    if warm:   # e.g. "fetch_events.geo_index": a loader the scripts call anyway; its result stays in memory for every run
        try:
            mod, fn = warm.rsplit(".", 1); getattr(sys.modules[mod], fn)()
        except BaseException as e: print("zygote: warm %s failed: %s" % (warm, type(e).__name__), flush=True)
    builtins.open = _open
    for m in list(sys.modules.values()):   # the sources of every module loaded from the project
        f = getattr(m, "__file__", None)
        if f and not f.startswith(sys.base_prefix) and not f.startswith(sys.prefix): seen.add(os.path.abspath(f))
    def _sig(p):
        try:
            st = os.stat(p); return (st.st_mtime, st.st_size)
        except OSError: return None
    def _hash(p):
        try: return hashlib.sha1(_open(p, "rb").read()).hexdigest()
        except OSError: return None
    watch = {p: [_sig(p), _hash(p)] for p in seen}
    def changed():
        for p, v in watch.items():
            s = _sig(p)
            if s == v[0]: continue
            h = _hash(p)
            if h != v[1]: return p
            v[0] = s   # touched but the same content: still the same
        return None

    try: os.unlink(sock_path)
    except OSError: pass
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); srv.bind(sock_path + ".tmp"); os.replace(sock_path + ".tmp", sock_path)
    srv.listen(64); parent = os.getppid(); kids = {}   # pid -> connection
    print("zygote: ready, %d modules, watching %d files" % (len(sys.modules), len(watch)), flush=True)
    while True:
        if os.getppid() != parent: os._exit(0)   # the runner is gone
        r, _, _ = select.select([srv], [], [], 0.02 if kids else 0.2)
        if r:
            conn, _ = srv.accept(); conn.settimeout(5)
            try:
                buf = b""
                while not buf.endswith(b"\n"):
                    b = conn.recv(65536)
                    if not b: break
                    buf += b
                req = json.loads(buf.decode("utf-8"))
            except Exception: conn.close(); req = None
            if req is not None:
                ch = changed()
                if ch:
                    print("zygote: %s changed, restarting" % ch, flush=True)
                    try: conn.sendall(b"restart\n")
                    except OSError: pass
                    conn.close(); srv.close()
                    try: os.unlink(sock_path)
                    except OSError: pass
                    os._exit(0)
                pid = os.fork()
                if pid == 0: _child(req, srv, conn, kids, runpy, traceback)
                kids[pid] = conn
                try: conn.sendall(("pid %d\n" % pid).encode())
                except OSError: pass
        while kids:
            try: pid, st = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError: break
            if not pid: break
            conn = kids.pop(pid, None)
            rc = -os.WTERMSIG(st) if os.WIFSIGNALED(st) else os.WEXITSTATUS(st)
            if conn:
                try: conn.sendall(("rc %d\n" % rc).encode())
                except OSError: pass
                conn.close()

def _child(req, srv, conn, kids, runpy, traceback):
    code = 1
    try:
        srv.close(); conn.close()
        for c in kids.values():
            try: c.close()
            except Exception: pass
        signal.signal(signal.SIGCHLD, signal.SIG_DFL)
        if req.get("nice"):
            try: os.nice(int(req["nice"]))
            except Exception: pass
        fd = os.open(req["out"], os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.dup2(fd, 1); os.dup2(fd, 2); os.close(fd)
        sys.stdout = open(1, "w", encoding="utf-8", errors="replace", closefd=False)
        sys.stderr = open(2, "w", encoding="utf-8", errors="replace", closefd=False)
        os.chdir(req["cwd"])
        script = req["script"]
        sys.argv = [script]; sys.path.insert(0, os.path.dirname(script))   # as `python3 script.py`: the script's folder first
        if "random" in sys.modules: sys.modules["random"].seed()     # a fork must not repeat the warm process's random sequence
        os.environ["RQ_RUN_T0"] = repr(time.time())   # this run's start (a module imported once by the warm process must not use its own import time)
        try:
            runpy.run_path(script, run_name="__main__"); code = 0
        except SystemExit as e:
            c = e.code
            if c is None: code = 0
            elif isinstance(c, int): code = c
            else: print(c, file=sys.stderr); code = 1
        except BaseException:
            traceback.print_exc(); code = 1
    finally:
        try: sys.stdout.flush(); sys.stderr.flush()
        except Exception: pass
        os._exit(code & 0xFF if code >= 0 else 1)


# ======================================================================= the runner side
class Warm:
    """one warm process for one room. run() -> (rc, output lines) | raises subprocess.TimeoutExpired | returns None = not
    available now (the caller then runs the script the old way)."""
    def __init__(self, name, sock_dir, env, cwd, mods, warm="", log=print):
        self.name, self.env, self.cwd, self.mods, self.warm, self.log = name, env, cwd, mods, warm, log
        self.sock = os.path.join(sock_dir, ".warm-%s.sock" % name)
        self.proc = None; self.lock = threading.Lock(); self.fails = []; self.off_until = 0
        self.logf = os.path.join(sock_dir, ".warm-%s.log" % name)

    def _start(self):
        try: os.unlink(self.sock)
        except OSError: pass
        lf = open(self.logf, "a")
        self.proc = subprocess.Popen([sys.executable, os.path.abspath(__file__), self.sock, self.warm] + list(self.mods),
                                     cwd=self.cwd, env=self.env, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        lf.close(); self.started = time.time()

    def _ready(self):
        with self.lock:
            if time.time() < self.off_until: return False
            if self.proc is None or self.proc.poll() is not None: self._start(); return False
            return os.path.exists(self.sock)

    def _failed(self, why):
        t = time.time(); self.fails = [x for x in self.fails if t - x < 3600] + [t]
        if len(self.fails) >= 3:   # three failures in an hour: the old way for an hour, then try again
            self.off_until = t + 3600; self.fails = []; self.log("warm runner %s: off for an hour (%s)" % (self.name, why))
            self.stop()

    def stop(self):
        with self.lock:
            if self.proc and self.proc.poll() is None:
                try: self.proc.terminate(); self.proc.wait(10)
                except Exception:
                    try: self.proc.kill()
                    except Exception: pass
            self.proc = None

    def run(self, script, cwd, timeout, nice=0):
        if not self._ready(): return None
        out = os.path.join(cwd, ".run-%s-%d-%d.out" % (os.path.basename(script), os.getpid(), threading.get_ident()))
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); s.settimeout(60)
        pid = None; t0 = time.time()
        try:
            s.connect(self.sock)
            s.sendall((json.dumps({"script": script, "cwd": cwd, "out": out, "nice": nice}) + "\n").encode())
            f = s.makefile("rb"); line = f.readline().decode().strip()
            if line == "restart" or not line.startswith("pid "):
                with self.lock:
                    if self.proc: self.proc.wait(10)
                return None
            pid = int(line[4:])
            s.settimeout(max(1, timeout - (time.time() - t0)))
            try: line = f.readline().decode().strip()
            except socket.timeout:
                try: os.kill(pid, signal.SIGKILL)
                except OSError: pass
                raise subprocess.TimeoutExpired(script, timeout)
            if not line.startswith("rc "): self._failed("no result"); return None if pid is None else (1, ["warm runner: no result"])
            rc = int(line[3:])
            try: txt = open(out, encoding="utf-8", errors="replace").read()
            except OSError: txt = ""
            return rc, txt.strip().splitlines()
        except subprocess.TimeoutExpired: raise
        except Exception as e:
            if pid is None: self._failed(type(e).__name__); return None   # never started: the caller runs it the old way
            return 1, ["warm runner error: %s" % type(e).__name__]
        finally:
            try: s.close()
            except Exception: pass
            try: os.unlink(out)
            except OSError: pass


if __name__ == "__main__":
    _serve(sys.argv[1], sys.argv[2], sys.argv[3:])
