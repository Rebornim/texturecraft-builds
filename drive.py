"""The four steps of TEST.txt with the real mouse. The app's log is cut at each mark, so every line belongs to a step.

While a step waits for something to leave the screen nothing is sent to the app: a request would wake it."""
import ctypes, glob, json, os, sys, time, traceback
from ctypes import wintypes
from tcdrive import App, U

exe, scale, steps = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
marks = open("out/marks.txt", "w", encoding="utf8")


class Step:
    def __init__(self, *size):
        known = set(glob.glob("app/texturecraft-test-log-*.txt"))
        self.app = App(exe, *size)
        self.path = (set(glob.glob("app/texturecraft-test-log-*.txt")) - known).pop()
        self.at = 0
        self.mark("start")

    def mark(self, name):
        with open(self.path, "rb") as f:
            f.seek(self.at); text = f.read()
        self.at += len(text)
        marks.write(text.decode("utf8", "replace") + f"\n######## {name} ({os.path.basename(self.path)})\n"); marks.flush()
        print("mark", name, flush=True)

    def shot(self, name):
        self.app.shot(f"s{scale}-{name}"); self.mark(f"shot {name}")

    def ppp(self): return U.GetDpiForWindow(wintypes.HWND(self.app.hwnd)) / 96

    def nodes(self, query):
        r = self.app.call("ui.inspect", {"query": query, "limit": 60})
        return r.get("widgets") or []

    def all(self, name, role=None):
        out = []
        for index in range(20):
            p = {"name": name, "index": index}
            if role: p["role"] = role
            try: out.append(self.app.call("ui.find", p))
            except RuntimeError as e:
                if not out: print("find", name, e, flush=True)
                break
        return out

    def middle(self, name, role=None, index=0):
        found = self.all(name, role)
        if not found: raise RuntimeError(f"not on screen: {name}")
        r = found[index]["rect"]; k = self.ppp()
        if isinstance(r, dict): r = [r[c] for c in ("x", "y", "w", "h")]
        print(name, role, len(found), json.dumps(found[index])[:300], flush=True)
        return (r[0] + r[2] / 2) * k, (r[1] + r[3] / 2) * k

    def glide(self, x, y, steps=12):
        """Moves as a hand does, through points on the way."""
        p = wintypes.POINT(); U.GetCursorPos(ctypes.byref(p)); U.ScreenToClient(wintypes.HWND(self.app.hwnd), ctypes.byref(p))
        for i in range(1, steps + 1):
            self.app.move(p.x + (x - p.x) * i / steps, p.y + (y - p.y) * i / steps); time.sleep(.03)

    def press(self, at, quick=False):
        if quick:
            self.app.move(*at); U.mouse_event(2, 0, 0, 0, 0); time.sleep(.03); U.mouse_event(4, 0, 0, 0, 0)
        else:
            self.glide(*at); time.sleep(.4); U.mouse_event(2, 0, 0, 0, 0); time.sleep(.08); U.mouse_event(4, 0, 0, 0, 0)

    def size(self):
        r = wintypes.RECT(); U.GetClientRect(wintypes.HWND(self.app.hwnd), ctypes.byref(r)); return r.right, r.bottom

    def rest(self, name):
        """The mouse in the middle of the view, still for 5 s."""
        w, h = self.size(); self.glide(w * .45, h * .4)
        for wait in (.3, 1.2, 3.5):
            time.sleep(wait); self.shot(f"{name}-after-{wait}")

    def project(self):
        self.app.run("project.sample"); time.sleep(25); self.shot("project")


def tips(s):
    s.project()
    for turn in range(2):
        at = s.middle("Thumbnail size", "button"); s.mark("thumb hover"); s.glide(*at); time.sleep(2); s.shot(f"tips-thumb{turn}-tip")
        s.press(at); time.sleep(1.5); s.shot(f"tips-thumb{turn}-menu")
        row = s.middle(["List", "Large"][turn] if s.all(["List", "Large"][turn]) else "Small", None, -1); s.press(row); s.rest(f"tips-thumb{turn}")
    at = s.middle("Thumbnail size", "button"); s.glide(*at); time.sleep(2); s.rest("tips-thumb-only-hover")
    s.press(at); time.sleep(1); s.rest("tips-thumb-menu-left-open"); s.app.key(0x1B, True); s.app.key(0x1B, False); time.sleep(1)
    print("modes", json.dumps(s.nodes("Switch to"))[:1500], flush=True)
    for turn in range(2):
        for name in ("Switch to rendering mode", "Switch to baking mode", "Switch to edition mode"):
            hit = [n for n in s.nodes(name) if "rect" in n]
            if not hit: print("no", name); continue
            full = hit[0].get("label") or hit[0].get("name")
            at = s.middle(full); s.mark(f"mode {name}"); s.glide(*at); time.sleep(2); short = name.split()[2]; s.shot(f"tips-{short}{turn}-tip")
            s.press(at, quick=turn == 1); time.sleep(.3); s.rest(f"tips-{short}{turn}")


def cut(s):
    s.project(); s.app.run("tool.brush", size=40); time.sleep(3)
    hwnd = wintypes.HWND(s.app.hwnd)
    def hover(name):
        s.glide(*[v * .4 for v in s.size()]); time.sleep(1)
        at = s.middle("Restore defaults", "button"); s.glide(*at); time.sleep(2.5); s.shot(f"cut-{name}")
        s.glide(*[v * .4 for v in s.size()]); time.sleep(1)
    hover("start")
    U.ShowWindow(hwnd, 3); time.sleep(4); hover("maximized")
    U.ShowWindow(hwnd, 9); time.sleep(2)
    for name, x, y, w, h in [("small", 60, 40, 1250, 800), ("right-edge", 1920 - 1250, 40, 1250, 800), ("past-the-edge", 1920 - 1230, 40, 1250, 800)]:
        U.SetWindowPos(hwnd, ctypes.c_void_p(0), x, y, w, h, 0); time.sleep(3); hover(name)


def reset(s):
    s.project()
    for turn, (answer, quick) in enumerate([("Cancel", False), ("Reset", False), ("Reset", False), ("Cancel", True), ("Reset", True), ("Reset", True)]):
        for dock in ("Assets",):
            closer = [n for n in s.nodes("Close") if dock in json.dumps(n)]
            print("closers", json.dumps(closer)[:500], flush=True)
            if closer:
                s.press(s.middle(closer[0].get("label") or closer[0].get("name"))); time.sleep(1.5)
        menu = s.middle("Window", None, 0); s.mark(f"reset {turn} {answer} quick={quick}"); s.press(menu, quick); time.sleep(.15 if quick else 1.5)
        row = None
        for name in ("Reset UI",):
            row = s.middle(name)
        if not quick: s.shot(f"reset{turn}-menu")
        s.press(row, quick); time.sleep(2); s.shot(f"reset{turn}-question")
        if s.all(answer, "button"):
            s.press(s.middle(answer, "button", -1), quick); time.sleep(2); s.shot(f"reset{turn}-after-{answer}")
        else: print("NO QUESTION", turn, flush=True); s.mark("NO QUESTION")


def recover(s):
    s.project()
    for turn, (open_menu, quick) in enumerate([(True, False), (True, True), (False, False), (False, True)]):
        w, h = s.size()
        for dy in (0, 30, 60): s.app.drag((w * .40, h * .42 + dy), (w * .47, h * .42 + dy), 5, 150, .3); time.sleep(1)
        time.sleep(45); s.shot(f"recover{turn}-painted"); s.app.close()
        s = Step(); time.sleep(8); s.shot(f"recover{turn}-started")
        not_now = s.middle("Not now", "button"); edit = s.middle("Edit", None, 0)
        s.mark(f"recover {turn} menu={open_menu} quick={quick}")
        if open_menu: s.press(edit, quick); time.sleep(.2 if quick else 1.5); s.shot(f"recover{turn}-menu")
        for click in (1, 2, 3):
            s.press(not_now, quick); time.sleep(2.5); s.shot(f"recover{turn}-click{click}")
            still = bool(s.all("Not now", "button")); s.mark(f"recover {turn} click {click}: {'STILL OPEN' if still else 'closed'}")
            if not still: break
        s.project()
    return s


for name in steps:
    print("==", name, flush=True); s = None
    try:
        # Full data from a former step would open its Recover prompt here
        import shutil; shutil.rmtree("app/texturecraft-test-data", ignore_errors=True)
        s = Step(*((1600, 960) if scale == 100 else (1280, 720) if scale == 150 else (1500, 800))); time.sleep(10); s.shot(f"{name}-begin")
        s = globals()[name](s) or s
    except (Exception, SystemExit):
        traceback.print_exc(); sys.stderr.flush()
        try: s.shot(f"{name}-FAILED")
        except Exception: pass
    finally:
        try: s.mark("end"); s.app.close()
        except Exception: traceback.print_exc()
