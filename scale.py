"""Sets the main screen's display scale live, as Settings > Display > Scale does, and prints what Windows reports."""
import ctypes, sys, time
U = ctypes.windll.user32
U.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
STEPS = [100, 125, 150, 175, 200]
want = int(sys.argv[1])
def dpi(): return U.GetDpiForSystem(), U.GetSystemMetrics(0), U.GetSystemMetrics(1), U.GetSystemMetrics(80)
import subprocess
print("before", dpi())
for value in [STEPS.index(want)]:
    ok = U.SystemParametersInfoW(0x009F, ctypes.c_uint(value), None, 1)
    print("set", want, "returned", ok); time.sleep(3)
class P(ctypes.Structure): _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
U.MonitorFromPoint.restype = ctypes.c_void_p
x, y = ctypes.c_uint(), ctypes.c_uint()
ctypes.windll.shcore.GetDpiForMonitor(ctypes.c_void_p(U.MonitorFromPoint(P(1, 1), 1)), 0, ctypes.byref(x), ctypes.byref(y))
print("monitor dpi", x.value, "screen", dpi())
