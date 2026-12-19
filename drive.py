import json, sys, time
from PIL import ImageGrab
from tcdrive import App

exe, build = sys.argv[1:3]
app = App(exe)
inspect = app.call("ui.inspect")
json.dump(inspect, open("out/inspect.json", "w"), indent=1)
json.dump(app.run("tool.state"), open("out/tool.json", "w"), indent=1)
json.dump(app.call("command.run", {"id": "viewport.symmetry.state"}) if False else app.call("session.inspect"), open("out/session.json", "w"), indent=1)
ImageGrab.grab().save("out/desktop.png")
start = app.shot("00-start")
W, H = start.size
x, y, w, h = inspect["viewport"]
print("window", W, H, "viewport", x, y, w, h)
cx, cy = x + w / 2, y + h / 2

for name, steps, ms in [("jump1", 1, 30), ("steps3", 3, 40), ("steps8", 8, 16), ("steps32", 32, 8), ("steps160", 160, 2)]:
    try:
        app.drag((cx - 80, cy), (cx + 80, cy), steps, ms); time.sleep(4)
        app.move(W / 2, 4); time.sleep(.6); app.shot(f"10-stroke-{name}")
        s = app.call("session.inspect"); print(name, json.dumps(s.get("history"))[:300])
        app.run("edit.undo"); time.sleep(3)
    except Exception as e:
        print("stroke", name, "failed:", e)

app.run("tool.clone"); time.sleep(1.5); app.shot("20-clone-none")
app.move(cx, cy); time.sleep(.5); app.key(0x56, True); time.sleep(.5); app.click(cx, cy); app.key(0x56, False); time.sleep(1.5)
app.shot("21-clone-set"); print("clone source", json.dumps(app.run("tool.state").get("clone_source")))

app.run("tool.paint"); time.sleep(1)
app.move(W - 170, H * .8); time.sleep(.5)
for i in range(70):
    app.wheel(-40); time.sleep(.45); app.shot(f"30-scroll-{i:02}", (W - 420, int(H * .3), W, H))
app.close()
