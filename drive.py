import json, sys, time, traceback
from tcdrive import App

exe, build = sys.argv[1:3]
BEFORE = build == "before"


def phase(fn, *size):
    print("==", fn.__name__, size, flush=True)
    app = None
    try:
        app = App(exe, *size); time.sleep(25)
        app.call("debug.frames"); time.sleep(4)
        print("frames", json.dumps(app.call("debug.frames"))[:400], flush=True)
        fn(app)
    except (Exception, SystemExit):
        traceback.print_exc(); sys.stderr.flush()
    finally:
        if app: app.close()


def ball(app):
    x, y, w, h = app.call("ui.inspect")["viewport"]
    return x + w / 2, y + h / 2


def view_shot(app, name):
    import base64
    try: open(f"out/{name}.png", "wb").write(base64.b64decode(app.call("viewport.screenshot", {"view": "3d"})["png"]))
    except Exception as e: print("view shot", e, flush=True)


def strokes(app):
    cx, cy = ball(app)
    # ms is above a software-rendered frame, so each step is a frame of its own, as on a real graphics card
    for name, steps, ms, hold in [("1-step", 1, 400, .5), ("4-steps", 4, 400, .5), ("40-steps", 40, 120, .5), ("burst", 4, 5, .02)]:
        app.drag((cx - 80, cy), (cx + 80, cy), steps, ms, hold); time.sleep(3)
        app.move(5, 500); time.sleep(25)
        app.shot(f"stroke-{name}"); view_shot(app, f"view-{name}"); print(name, json.dumps(app.call("session.inspect").get("history")), flush=True)
        print(app.under(cx, cy), flush=True)
        try: app.run("edit.undo")
        except RuntimeError as e: print(e)
        time.sleep(12)


def clone(app):
    cx, cy = ball(app); print(app.under(cx, cy), flush=True)
    app.run("tool.clone"); time.sleep(4); app.shot("clone-none")
    app.move(cx, cy); time.sleep(1); app.key(0x56, True); time.sleep(1); app.click(cx, cy); time.sleep(1); app.key(0x56, False); time.sleep(4)
    app.shot("clone-set"); print("clone source", json.dumps(app.run("tool.state").get("clone_source")), flush=True)


def scroll(app):
    W, H = app.shot().size
    app.move(W - 170, H * .85); time.sleep(1)
    for i in range(44):
        app.wheel(-40); time.sleep(1.2); app.shot(f"scroll-{i:02}", (W - 420, int(H * .4), W, H))


def alpha(app):
    W, H = app.shot().size
    tag = f"alpha-{W}x{H}"
    if BEFORE:
        # The tab row sits right above the stroke preview: found by its place in the first run
        tab = (1355 + W - 1600, 525 + (H - 1000) * .49)
    else:
        r = app.call("ui.find", {"name": "Alpha", "role": "tab"}) if False else None
        tab = (1360 + W - 1600, 529 + (H - 1000) * .49)
    app.shot(f"{tag}-0"); app.click(*tab); time.sleep(3); app.shot(f"{tag}-1")
    if not BEFORE:
        try:
            found = app.call("ui.find", {"name": "Alpha source"}); print("slot", json.dumps(found)[:400], flush=True)
        except RuntimeError as e:
            print("find", e, flush=True)
    spots = [(W - 200, tab[1] + dy) for dy in (155, 180, 205)]
    if not BEFORE:
        x, y, w, h = found["rect"]; spots = [(x + w / 2, y + h / 2)]
    for k, at in enumerate(spots):
        app.click(*at); time.sleep(3); app.shot(f"{tag}-2-{k}")
        app.wheel(-120); time.sleep(2); app.shot(f"{tag}-3-{k}")
        app.key(0x1B, True); app.key(0x1B, False); time.sleep(2)


def start(app):
    app.shot(f"start-{MODE}")


import winreg
KEY = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
for MODE in ("as-is", "light", "dark"):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as k:
        if MODE == "as-is":
            try: print("AppsUseLightTheme", winreg.QueryValueEx(k, "AppsUseLightTheme"), flush=True)
            except OSError as e: print("AppsUseLightTheme", e, flush=True)
        else:
            winreg.SetValueEx(k, "AppsUseLightTheme", 0, winreg.REG_DWORD, int(MODE == "light"))
    if MODE != "as-is": phase(start, 1600, 1000)
phase(alpha, 1600, 1000)
phase(alpha, 1900, 1030)
