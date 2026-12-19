import ctypes, json, sys, time, traceback
from ctypes import wintypes
from tcdrive import App, U

exe = sys.argv[1]


def phase(fn, *size):
    print("==", fn.__name__, size, flush=True)
    app = None
    try:
        app = App(exe, *size); time.sleep(25)
        fn(app)
    except (Exception, SystemExit):
        traceback.print_exc(); sys.stderr.flush()
    finally:
        if app: app.close()


def spot(app, name, role=None):
    found = app.call("ui.find", {"name": name, **({"role": role} if role else {})})
    print(name, json.dumps(found)[:300], flush=True)
    x, y, w, h = found["rect"]
    return x + w / 2, y + h / 2


def escape(app):
    app.key(0x1B, True); app.key(0x1B, False)


def open_and_close(app, tag, at):
    """Opens the popup at `at`, presses Escape with the mouse still and watches it go"""
    app.move(*at); time.sleep(2); app.shot(f"{tag}-0-rest")
    app.click(*at); time.sleep(3); app.shot(f"{tag}-1-open")
    escape(app)
    for wait in (.3, 1, 3):
        time.sleep(wait); app.shot(f"{tag}-2-{wait}s-after-escape")


def menus(app):
    for tag, name, role in [("effect", "Add effect", "button"), ("file", "File", None), ("viewmode", "View mode", None), ("camera", "View camera", None), ("shader", "Show or hide texture sets", "button")]:
        try: open_and_close(app, tag, spot(app, name, role))
        except RuntimeError as e: print(tag, e, flush=True)
        time.sleep(2)


def alpha(app):
    app.click(*spot(app, "Alpha", "tab")); time.sleep(3)
    open_and_close(app, "alpha", spot(app, "Alpha source"))


def floated(app):
    from PIL import ImageGrab
    # Not on top any more, or it would cover the window that Layers gets
    U.SetWindowPos(wintypes.HWND(app.hwnd), ctypes.c_void_p(-2), 0, 0, 0, 0, 0x0003)
    W, H = app.shot().size
    app.drag(spot(app, "Layers", "tab"), (W * .45, H * .45), 12, 150, .5); time.sleep(8)
    ImageGrab.grab().save("out/float-0.png")
    at = spot(app, "Add effect", "button")
    app.click(*at); time.sleep(3); ImageGrab.grab().save("out/float-1-open.png")
    escape(app)
    for wait in (.3, 1, 3):
        time.sleep(wait); ImageGrab.grab().save(f"out/float-2-{wait}s-after-escape.png")


phase(menus, 1600, 1000)
phase(alpha, 1600, 1000)
phase(floated, 1600, 1000)
