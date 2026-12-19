"""The four steps of TEST.txt with the real mouse, in an app started the way a person starts it (no control port).

A scout run with the control port first writes down where the buttons are; its window has the same size. The app's log is
cut at each mark, so every line belongs to a step. Nothing but the mouse and the keyboard reaches the app."""
import ctypes, glob, json, os, shutil, sys, time, traceback
from ctypes import wintypes
from tcdrive import App, U

exe, scale, steps = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
K = scale / 100
SIZE = (1600, 960) if scale == 100 else (1800, 1000)
PROJECT = os.path.abspath("small.tcraft")
DATA = "app/texturecraft-test-data"
marks = open("out/marks.txt", "w", encoding="utf8")
spot = {}
# Only the runs that have a project open, on the sample project, with the app busy for as long as it likes
GPU = os.environ.get("N1_GPU_LAYERS") == "1"


class Step:
    def __init__(self, project=True, control=False, fresh=True, settle=True):
        if fresh: shutil.rmtree(DATA, ignore_errors=True)
        known = set(glob.glob("app/texturecraft-test-log-*.txt")); time.sleep(1.2)
        self.app = App(exe, *SIZE, args=[PROJECT] if project else [], control=control)
        self.path = (set(glob.glob("app/texturecraft-test-log-*.txt")) - known).pop(); self.at = 0
        self.mark("start"); settle and self.settle(90 if project and not control else 60)

    def settle(self, most=60):
        """Waits until the log stops growing and the app uses no processor time."""
        h = ctypes.c_void_p(int(self.app.proc._handle)); last = None
        def used():
            t = [wintypes.FILETIME() for _ in range(4)]; ctypes.windll.kernel32.GetProcessTimes(h, *[ctypes.byref(x) for x in t])
            return sum((x.dwHighDateTime << 32 | x.dwLowDateTime) for x in t[2:]) / 1e7
        for i in range(most // 2):
            before = used(); time.sleep(2); last = used() - before
            if i > 2 and last < .15: break
        print(f"settled after {i * 2} s, {last:.2f} s of processor in the last 2 s", flush=True)

    def mark(self, name):
        with open(self.path, "rb") as f: f.seek(self.at); text = f.read()
        self.at += len(text); text = text.decode("utf8", "replace")
        marks.write(text + f"\n######## {name} ({os.path.basename(self.path)})\n"); marks.flush()
        return text

    def shot(self, name):
        self.app.shot(f"s{scale}-{name}"); return self.mark(f"shot {name}")

    def glide(self, x, y, steps=12):
        p = wintypes.POINT(); U.GetCursorPos(ctypes.byref(p)); U.ScreenToClient(wintypes.HWND(self.app.hwnd), ctypes.byref(p))
        for i in range(1, steps + 1):
            self.app.move(p.x + (x - p.x) * i / steps, p.y + (y - p.y) * i / steps); time.sleep(.02)

    def go(self, at, jump=False): self.app.move(*at) if jump else self.glide(*at)

    def press(self, at, quick=False):
        """`quick`: the mouse jumps there and clicks at once, as an automated tester's does."""
        self.go(at, quick); time.sleep(.05 if quick else .35)
        U.mouse_event(2, 0, 0, 0, 0); time.sleep(.04 if quick else .08); U.mouse_event(4, 0, 0, 0, 0)

    def key(self, vk): self.app.key(vk, True); time.sleep(.05); self.app.key(vk, False)

    def away(self, name, jump):
        w, h = SIZE; self.go((w * .42, h * .86), jump)
        time.sleep(5); return self.shot(name)

    def close(self): self.mark("end"); self.app.close()


def widgets(s, query=None):
    p = {"limit": 500}
    if query: p["query"] = query
    return s.app.call("ui.inspect", p)["widgets"]["widgets"] if isinstance(s.app.call("ui.inspect", p)["widgets"], dict) else s.app.call("ui.inspect", p)["widgets"]


def keep(key, found, pick=0):
    if not found: print("SCOUT: not found", key, flush=True); return
    x0, y0, x1, y1 = found[pick]["rect"]; spot[key] = ((x0 + x1) / 2 * K, (y0 + y1) / 2 * K)


def scout():
    s = Step(project=False, control=True); app = s.app
    app.run(*["project.sample"]) if GPU else app.run("project.new", mesh="material_ball", resolution=256, name="Small"); s.settle(); app.run("file.save", path=PROJECT); s.settle(); s.shot("scout")
    all_ = widgets(s); json.dump(all_, open("out/widgets.json", "w"), indent=0)
    def named(text, role=None, items=None): return [n for n in (items or widgets(s)) if n.get("label") == text and (role is None or n["role"] == role) and "rect" in n]
    keep("thumb", named("Thumbnail size", "Button", all_))
    for mode in ("rendering", "baking", "edition"): keep(mode, [n for n in all_ if (n.get("label") or "").startswith(f"Switch to {mode}")])
    for i, n in enumerate(named("Restore defaults", "Button", all_)): keep(f"restore{i}", [n])
    keep("assets x", [n for n in all_ if "Assets" in (n.get("label") or "") and "lose" in (n.get("label") or "")])
    rail = sorted((n for n in widgets(s, None) + widgets(s, "Display") + widgets(s, "Export") + widgets(s, "History") if n["role"] == "Button" and "rect" in n and n["rect"][0] * K > SIZE[0] - 45 * K and n["rect"][1] > 40), key=lambda n: n["rect"][1])
    seen = []
    for n in rail:
        if n["rect"] not in seen: seen.append(n["rect"]); keep(f"rail{len(seen) - 1}", [n]); print("rail", n.get("label"), flush=True)
    for menu in ("Window", "Edit"): keep(menu, [n for n in named(menu, None, all_) if n["role"] not in ("Group", "Window") and n["rect"][1] < 30])
    print(json.dumps(spot), flush=True)
    s.press(spot["thumb"]); time.sleep(2)
    for row in ("Small", "Medium", "Large", "List"): keep(row, [n for n in widgets(s, row) if n.get("label") == row and "Menu" in n["role"]])
    s.key(0x1B); time.sleep(1.5)
    s.press(spot["Window"]); time.sleep(2); s.shot("scout-window-menu"); keep("Reset UI", [n for n in widgets(s, "Reset UI") if (n.get("label") or "").startswith("Reset UI") and n["role"] != "Menu"])
    s.press(spot["Reset UI"]); time.sleep(2); s.shot("scout-question"); keep("Reset", named("Reset", "Button", widgets(s, "Reset")), -1); keep("Cancel", named("Cancel", "Button", widgets(s, "Cancel")), -1)
    s.key(0x1B); time.sleep(1); s.close(); print(json.dumps(spot), flush=True)


def tips():
    for project, jump in ((True, False), (True, True)) if GPU else ((False, False), (False, True), (True, True)):
        tag = ("project-" if project else "empty-") + ("jump" if jump else "glide"); s = Step(project)
        s.go(spot["thumb"], jump); time.sleep(2.5); s.shot(f"tips-{tag}-thumb-tip"); s.away(f"tips-{tag}-thumb-hover-left", jump)
        for row in ("Large", "Medium"):
            s.press(spot["thumb"], jump); time.sleep(1.5); s.shot(f"tips-{tag}-{row}-menu"); s.press(spot[row], jump); time.sleep(.3); s.away(f"tips-{tag}-{row}-left", jump)
        for mode in ("rendering", "edition", "baking", "edition"):
            s.go(spot[mode], jump); time.sleep(2.5); s.shot(f"tips-{tag}-{mode}-tip"); s.press(spot[mode], jump); time.sleep(.3); s.away(f"tips-{tag}-{mode}-left", jump)
            # The mouse stays on the button after the click, so the tooltip may come back, then leaves
            s.press(spot[mode], jump); time.sleep(2); s.shot(f"tips-{tag}-{mode}-stayed"); s.away(f"tips-{tag}-{mode}-stayed-left", jump)
        s.close()


def cut():
    # A tooltip's first showing after a start is the one whose size is not known yet
    for project, jump in ((True, False), (True, True)) if GPU else ((False, True), (False, False), (False, True), (True, True)):
        tag = f"{'project' if project else 'empty'}-{'jump' if jump else 'glide'}"; s = Step(project)
        for name in [n for n in spot if n.startswith("rail" if not project else "restore")][:6]:
            if spot[name][1] > SIZE[1] - 40 * K: continue
            s.go((SIZE[0] * .42, SIZE[1] * .86), jump); time.sleep(1.5)
            s.go(spot[name], jump); time.sleep(3); s.shot(f"cut-{tag}-{name}")
        s.close()


def reset():
    for project, quick in ((True, False), (True, True)) if GPU else ((False, False), (False, True), (True, True)):
        tag = ("project-" if project else "empty-") + ("quick" if quick else "calm"); s = Step(project)
        for turn, answer in enumerate(["Cancel", "Reset", "Reset", "Cancel", "Reset", "Reset", "Reset", "Reset"]):
            s.press(spot["assets x"], quick); time.sleep(1.5)
            s.press(spot["Window"], quick); time.sleep([1.2, .6, .25, .12][turn % 4] if quick else 1.2)
            s.press(spot["Reset UI"], quick); time.sleep(2.5); text = s.shot(f"reset-{tag}{turn}-asked")
            print(tag, turn, "opened" if "question opened" in text else "NO QUESTION", "RESET" if "RESET the" in text else "", flush=True)
            s.press(spot[answer], quick); time.sleep(2.5); text = s.shot(f"reset-{tag}{turn}-{answer}")
            print(tag, turn, answer, "RESET" if "RESET the" in text else "not reset", flush=True)
        # A double click on the row: the second press comes while the question opens
        s.press(spot["Window"], True); time.sleep(1); s.press(spot["Reset UI"], True); time.sleep(.06); s.press(spot["Reset UI"], True); time.sleep(3)
        text = s.shot(f"reset-{tag}-double"); print("double", text.count("question opened"), "opened", text.count("RESET the"), "reset", flush=True); s.close()


def busy():
    """The same moves while layers composite: after each stroke, and while the project opens."""
    w, h = SIZE
    for jump in (False, True):
        tag = "jump" if jump else "glide"; s = Step(True)
        for i, name in enumerate(["thumb", "rendering", "baking", "restore0", "thumb", "rendering"]):
            if name not in spot: continue
            s.app.drag((w * .30, h * (.40 + .03 * i)), (w * .36, h * (.40 + .03 * i)), 8, 20, .05)
            s.go(spot[name], jump); time.sleep(1.5); s.shot(f"busy-{tag}{i}-{name}-tip")
            if name != "restore0": s.press(spot[name], jump); time.sleep(.2)
            if name == "thumb": s.press(spot["Large" if i else "Medium"], jump)
            s.away(f"busy-{tag}{i}-{name}-left", jump)
            if name != "thumb": s.press(spot["edition"], jump); time.sleep(1); s.away(f"busy-{tag}{i}-{name}-back", jump)
        for turn in range(4):
            s.app.drag((w * .30, h * (.40 + .03 * turn)), (w * .36, h * (.40 + .03 * turn)), 8, 20, .05)
            s.press(spot["Window"], jump); time.sleep(.3); s.press(spot["Reset UI"], jump); time.sleep(2.5); text = s.shot(f"busy-{tag}-reset{turn}-asked")
            print("busy reset", tag, turn, "opened" if "question opened" in text else "NO QUESTION", "RESET" if "RESET the" in text else "", flush=True)
            s.press(spot["Cancel"], jump); time.sleep(2.5); text = s.shot(f"busy-{tag}-reset{turn}-cancel"); print("after cancel", "RESET" if "RESET the" in text else "not reset", flush=True)
        s.close()


def find_not_now():
    import uiautomation as auto
    auto.SetGlobalSearchTimeout(20)
    b = auto.ControlFromHandle(STEP.app.hwnd).ButtonControl(Name="Not now"); r = b.BoundingRectangle
    x, y = STEP.app.to_screen(0, 0); spot["Not now"] = ((r.left + r.right) / 2 - x, (r.top + r.bottom) / 2 - y); print("Not now", spot["Not now"], flush=True)


def recover():
    global STEP
    s = Step(); w, h = SIZE
    for dy in (0, 30, 60): s.app.drag((w * .30, h * .42 + dy), (w * .36, h * .42 + dy), 5, 150, .3); time.sleep(1)
    time.sleep(45); s.shot("recover-painted"); s.close()
    print("data", [(p, os.path.getsize(p)) for p in glob.glob(DATA + "/**/*", recursive=True) if os.path.isfile(p)], flush=True)
    for turn, kind in enumerate(["find", "menu", "menu, two clicks at once", "menu, window behind another", "menu, menu again", "no menu"]):
        menu, quick = kind.startswith("menu"), True
        # Each end is a killed app, so the next start offers the same copy again
        saved = "saved-data"
        if turn == 0: shutil.copytree(DATA, saved)
        else: shutil.rmtree(DATA, ignore_errors=True); shutil.copytree(saved, DATA)
        s = STEP = Step(project=GPU, fresh=False); s.shot(f"recover{turn}-start")
        if turn == 0: find_not_now(); s.close(); continue
        if "behind" in kind:
            import subprocess
            note = subprocess.Popen(["notepad.exe"]); time.sleep(3)
        if menu: s.press(spot["Edit"], quick); time.sleep(1.5); s.shot(f"recover{turn}-menu")
        if "again" in kind: s.app.move(spot["Window"][0], spot["Window"][1]); time.sleep(1); s.shot(f"recover{turn}-window-menu")
        if "two" in kind: s.press(spot["Not now"], True); time.sleep(.06)
        for click in (1, 2, 3):
            s.press(spot["Not now"], quick); time.sleep(3); text = s.shot(f"recover{turn}-click{click}")
            print("recover", turn, kind, "click", click, "CLOSED" if "recover dialog:" in text else "still open", flush=True)
            if "recover dialog:" in text: break
        if "behind" in kind: os.system("taskkill /f /im notepad.exe >nul 2>&1")
        s.close()


def frozen():
    """Clicks that arrive while the window is frozen by the first compositing after a stroke or a start."""
    global STEP
    w, h = SIZE
    def stroke(s, i): s.app.drag((w * .30, h * (.40 + .03 * i)), (w * .36, h * (.40 + .03 * i)), 8, 20, .05)
    for gap in (.12, .6, 1.5):
        s = Step(True)
        stroke(s, 0); s.press(spot["Window"], True); time.sleep(gap); s.press(spot["Reset UI"], True)
        for at in (1, 4, 20):
            time.sleep(at); text = s.shot(f"frozen-reset{gap}-after{at}")
            print("frozen reset", gap, at, "opened" if "question opened" in text else "-", "RESET" if "RESET the" in text else "", flush=True)
        s.press(spot["Cancel"], True); time.sleep(4); text = s.shot(f"frozen-reset{gap}-cancel"); print("cancel", "RESET" if "RESET the" in text else "not reset", flush=True)
        s.go(spot["thumb"], True); time.sleep(2.5); s.shot(f"frozen-tip{gap}-shown")
        s.app.key(0x11, True); s.key(0x5A); s.app.key(0x11, False); s.app.move(w * .42, h * .86)
        for at in (1, 4, 15): time.sleep(at); s.shot(f"frozen-tip{gap}-left{at}")
        s.close()
    s = Step(); [stroke(s, i) for i in range(3)]; time.sleep(60); s.shot("frozen-painted"); s.close()
    saved = "saved-frozen"; shutil.copytree(DATA, saved)
    for turn, gap in enumerate((None, .3, 1.5, 3)):
        shutil.rmtree(DATA, ignore_errors=True); shutil.copytree(saved, DATA)
        s = STEP = Step(fresh=False, settle=gap is None); s.shot(f"frozen-recover{turn}-start")
        if gap is None: find_not_now(); s.close(); continue
        s.press(spot["Edit"], True); time.sleep(gap)
        for click in (1, 2):
            s.press(spot["Not now"], True); time.sleep(gap); text = s.shot(f"frozen-recover{turn}-click{click}")
            print("frozen recover", gap, click, "CLOSED" if "recover dialog:" in text else "still open", flush=True)
        time.sleep(20); text = s.shot(f"frozen-recover{turn}-later"); print("frozen recover", gap, "later", "CLOSED" if "recover dialog:" in text else "-", flush=True)
        s.close()


STEP = None
for step in [scout] + [globals()[name] for name in steps]:
    print("==", step.__name__, flush=True)
    try: step()
    except (Exception, SystemExit):
        traceback.print_exc(); sys.stderr.flush()
        from PIL import ImageGrab
        ImageGrab.grab().convert("RGB").save(f"out/s{scale}-{step.__name__}-FAILED.png")
    os.system("taskkill /f /im texturecraft.exe >nul 2>&1"); time.sleep(2)
