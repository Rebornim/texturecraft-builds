"""Starts the app, talks to its control port and moves the real Windows mouse and keyboard over its window."""
import base64, ctypes, io, json, os, socket, subprocess, time
from ctypes import wintypes
from PIL import Image, ImageGrab

U = ctypes.windll.user32
U.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
PORT, TOKEN = 7911, "n1-windows-drive-token"
WHEEL, DOWN, UP, MOVE = 0x0800, 0x0002, 0x0004, 0x8001


class App:
    def __init__(self, exe, w=1600, h=1000, args=(), control=True):
        env = dict(os.environ, TEXTURECRAFT_CONTROL_TOKEN=TOKEN)
        self.log = open("out/app.log", "ab")
        self.proc = subprocess.Popen([exe, *args, *(["--control", str(PORT)] if control else [])], env=env, stdout=self.log, stderr=self.log)
        for _ in range(120):
            time.sleep(1)
            if self.proc.poll() is not None:
                raise SystemExit(f"app exited {self.proc.returncode}")
            try:
                if (self.call("ping") == "pong") if control else self.window(): break
            except (OSError, ValueError): pass
        else:
            raise SystemExit("no window")
        time.sleep(5)
        self.hwnd = self.window()
        # Physical pixels, the same way with and without the control port
        U.SetWindowPos(wintypes.HWND(self.hwnd), ctypes.c_void_p(0), 0, 0, w, h, 0); time.sleep(1.5)
        U.SetForegroundWindow(wintypes.HWND(self.hwnd)); time.sleep(1.5)

    def window(self):
        found = []
        @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        def each(hwnd, _):
            pid = wintypes.DWORD()
            U.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == self.proc.pid and U.IsWindowVisible(hwnd):
                r = wintypes.RECT(); U.GetWindowRect(hwnd, ctypes.byref(r))
                found.append(((r.right - r.left) * (r.bottom - r.top), hwnd))
            return True
        U.EnumWindows(each, 0)
        return max(found)[1]

    def resize(self, w, h):
        self.call("ui.resize", {"width": w, "height": h}); time.sleep(1.5)
        U.SetWindowPos(wintypes.HWND(self.hwnd), ctypes.c_void_p(0), 0, 0, 0, 0, 0x0001)
        U.SetForegroundWindow(self.hwnd); time.sleep(1.5)

    def call(self, method, params=None):
        with socket.create_connection(("127.0.0.1", PORT), timeout=90) as s:
            f = s.makefile("rwb")
            out = None
            for i, (m, p) in enumerate([("auth", {"token": TOKEN}), (method, params or {})]):
                f.write(json.dumps({"id": i, "method": m, "params": p}).encode() + b"\n"); f.flush()
                r = json.loads(f.readline())
                if not r.get("ok"):
                    raise RuntimeError(f"{m} {p}: {r.get('error')}")
                out = r.get("result")
            return out

    def run(self, id, **params):
        return self.call("command.run", {"id": id, "params": params})

    def shot(self, name=None, box=None):
        # A capture of the screen: the old build's own screenshot never answers once the mouse has moved
        r = wintypes.RECT(); U.GetClientRect(self.hwnd, ctypes.byref(r)); x, y = self.to_screen(0, 0)
        im = ImageGrab.grab().convert("RGB").crop((x, y, x + r.right, y + r.bottom))
        if box: im = im.crop(box)
        if name: im.save(f"out/{name}.png")
        return im

    def to_screen(self, x, y):
        p = wintypes.POINT(int(round(x)), int(round(y))); U.ClientToScreen(self.hwnd, ctypes.byref(p)); return p.x, p.y

    def move(self, x, y):
        sx, sy = self.to_screen(x, y); w, h = U.GetSystemMetrics(0), U.GetSystemMetrics(1)
        U.mouse_event(MOVE, int((sx * 65536 + w // 2) / w), int((sy * 65536 + h // 2) / h), 0, 0)

    def under(self, x, y):
        p = wintypes.POINT(*self.to_screen(x, y)); U.WindowFromPoint.restype = wintypes.HWND
        U.GetForegroundWindow.restype = wintypes.HWND
        return {"app": self.hwnd, "under": U.WindowFromPoint(p), "front": U.GetForegroundWindow(), "origin": self.to_screen(0, 0), "alive": not U.IsHungAppWindow(self.hwnd)}

    def click(self, x, y):
        self.move(x, y); time.sleep(.3); U.mouse_event(DOWN, 0, 0, 0, 0); time.sleep(.08); U.mouse_event(UP, 0, 0, 0, 0); time.sleep(.6)

    def wheel(self, delta):
        U.mouse_event(WHEEL, 0, 0, ctypes.c_uint(delta & 0xffffffff), 0)

    def drag(self, a, b, steps, ms, hold=.05):
        self.move(*a); time.sleep(.8); U.mouse_event(DOWN, 0, 0, 0, 0); time.sleep(hold)
        for i in range(1, steps + 1):
            self.move(a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps); time.sleep(ms / 1000)
        time.sleep(hold); U.mouse_event(UP, 0, 0, 0, 0)

    def key(self, vk, down):
        U.keybd_event(vk, U.MapVirtualKeyW(vk, 0), 0 if down else 2, 0)

    def close(self):
        self.proc.kill(); self.proc.wait(); time.sleep(2)
