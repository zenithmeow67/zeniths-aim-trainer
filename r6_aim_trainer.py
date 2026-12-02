"""R6 Aim Trainer Enhanced. Standard-library Tkinter edition for Python 3.15."""
import ctypes
import json
import math
import os
import random
import sys
import time
import tkinter as tk
from tkinter import messagebox, simpledialog
try:
    import winsound
except ImportError:
    winsound = None

APP_NAME = "Zenith's Aim Trainer"
ACCESS_KEY = "R6-Y6AYD-YNSHJ-31DRG-V8HIB"
TARGET_FPS = 144
ADS_OPTIC_MODIFIERS = {"1.0x": 0.6, "2.5x": 0.35}
DEFAULTS = {
    "dpi": 800, "hipfire_h": 10, "hipfire_v": 10, "multiplier": 0.00223,
    "ads": {"1.0x": 50, "2.5x": 50,
            "3.0x": 50, "4.0x": 50, "5.0x": 50, "12.0x": 50},
    "fov": 90, "controller_enabled": True, "controller_sens": 50,
    "deadzone": 18, "invert_y": False, "target_size": 30,
}
DRILLS = [
    ("Gridshot", "Hit targets as they appear across the arena.", 30, "click"),
    ("Microshot", "Small targets. Focus on precision.", 30, "click"),
    ("Sixshot", "Clear six targets in each wave.", 36, "click"),
    ("Flickshot", "Targets appear in unpredictable positions.", 30, "click"),
    ("Switch Track", "Switch quickly between targets.", 30, "click"),
    ("Reaction", "Wait for the target, then hit it.", 20, "reaction"),
    ("Smooth Tracking", "Keep your aim on the moving target.", 30, "track"),
    ("Strafe Tracking", "Track a target that changes direction.", 30, "track"),
    ("Precision", "Hit small targets without rushing.", 20, "click"),
    ("Recoil Control", "Hold fire and pull down to keep shots grouped.", 60, "recoil"),
    ("Warmup 5 min", "A short mixed warmup routine.", 300, "warmup"),
    ("Warmup 10 min", "A full mixed warmup routine.", 600, "warmup"),
    ("Warmup 15 min", "An extended mixed warmup routine.", 900, "warmup"),
]
BG, PANEL, PANEL2 = "#191813", "#25231d", "#302d25"
WHITE, MUTED, RED, GREEN, BLUE = "#f0e8d9", "#b8ad98", "#bb7062", "#93a07d", "#d2b179"
TEAL, PURPLE, GRID = "#c5a36d", "#87917b", "#343128"


def config_path():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "R6AimTrainer")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "settings.json")


CONFIG = config_path()


def load_settings():
    try:
        with open(CONFIG, "r", encoding="utf-8") as f:
            data = json.load(f)
        result = {**DEFAULTS, **data}
        result["ads"] = {**DEFAULTS["ads"], **{k: v for k, v in data.get("ads", {}).items()
                                                 if k not in ("1.5x", "2.0x")}}
        return result
    except (OSError, ValueError, TypeError):
        return {**DEFAULTS, "ads": DEFAULTS["ads"].copy()}


def save_settings(settings):
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)


def estimated_cm360(dpi, sens, multiplier):
    try:
        return 2.54 * 360.0 / (float(dpi) * float(sens) * float(multiplier))
    except (ValueError, ZeroDivisionError):
        return 0.0


class XInputController:
    """Small, dependency-free poller for Xbox-compatible Windows XInput pads."""
    class Gamepad(ctypes.Structure):
        _fields_ = [("buttons", ctypes.c_ushort), ("left_trigger", ctypes.c_ubyte),
                    ("right_trigger", ctypes.c_ubyte), ("lx", ctypes.c_short),
                    ("ly", ctypes.c_short), ("rx", ctypes.c_short), ("ry", ctypes.c_short)]

    def __init__(self):
        self.dll = None
        if sys.platform == "win32":
            for name in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
                try:
                    self.dll = ctypes.WinDLL(name)
                    break
                except OSError:
                    continue

    def read(self):
        if not self.dll:
            return None
        state_type = type("XInputState", (ctypes.Structure,),
                          {"_fields_": [("packet", ctypes.c_ulong), ("gamepad", self.Gamepad)]})
        state = state_type()
        if self.dll.XInputGetState(0, ctypes.byref(state)) != 0:
            return None
        pad = state.gamepad
        fire = bool(pad.buttons & 0x1000) or pad.right_trigger > 90
        aim = pad.left_trigger > 90
        scope_switch = bool(pad.buttons & 0x2000)
        lean_left = bool(pad.buttons & 0x0040)
        lean_right = bool(pad.buttons & 0x0080)
        lean = int(lean_right)-int(lean_left)
        return pad.lx / 32767, pad.ly / 32767, fire, aim, scope_switch, lean


class Trainer:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        screen_w, screen_h = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        window_w = min(1440, max(1000, screen_w-32))
        window_h = min(900, max(680, screen_h-80))
        self.windowed_geometry = f"{window_w}x{window_h}"
        self.fullscreen = False
        self.root.geometry(self.windowed_geometry)
        self.root.minsize(1000, 680)
        self.root.configure(bg=BG)
        self.canvas = tk.Canvas(root, bg=BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.settings = load_settings()
        self.key_var = tk.StringVar()
        self.key_entry = tk.Entry(self.root, textvariable=self.key_var, font=("Segoe UI", 16),
                                  bg=PANEL2, fg=WHITE, insertbackground=WHITE, relief="flat", show="•")
        self.controller = XInputController()
        self.controller_text = "Xbox-compatible controller not detected"
        self.mode = "key"
        self.key_error = ""
        self.selected = 0
        self.drill = DRILLS[0]
        self.menu_scroll = 0
        self.targets = []
        self.score = self.hits = self.misses = self.streak = self.best = 0
        self.reaction_times = []
        self.reaction_ready = self.reaction_start = 0
        self.started = time.time()
        self.duration = 30
        self.camera_x = self.camera_z = 0.0
        self.camera_y = 1.65
        self.camera_yaw = self.camera_pitch = 0.0
        self.camera_lean = self.controller_lean = 0.0
        self.scope_mode = "1.0x"
        self.ads_active = False
        self.mouse_ads_active = False
        self.controller_ads_active = False
        self.mouse_captured = False
        self.keys_down = set()
        self.last_frame = time.time()
        self.fps_value = 0
        self.fps_frames = 0
        self.fps_sample_start = self.last_frame
        self.last_controller_fire = False
        self.last_scope_toggle = False
        self.sfx_enabled = True
        self.particles = []
        self.recoil_impacts = []
        self.recoil_active = False
        self.recoil_shot_count = 0
        self.recoil_x = self.recoil_y = 0.0
        self.recoil_last_shot = 0.0
        self.last_particle_update = time.time()
        self.scene_ready = False
        self.scene_size = None
        self.scene_camera = None
        self.scene_last_update = 0.0
        self.dynamic_render = False
        self.hitboxes = []
        self.setting_hitboxes = []
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<ButtonPress-3>", self.aim_press)
        self.canvas.bind("<ButtonRelease-3>", self.aim_release)
        self.canvas.bind("<ButtonRelease-1>", self.mouse_release)
        self.canvas.bind("<Motion>", self.mouse_motion)
        self.canvas.bind("<MouseWheel>", self.wheel)
        self.root.bind("<Key>", self.keypress)
        self.root.bind("<KeyRelease>", self.key_release)
        self.root.bind("<FocusOut>", self.focus_out)
        self.root.bind("<FocusIn>", self.focus_in)
        self.root.bind("<Escape>", self.escape)
        self.root.bind("<F11>", self.toggle_fullscreen)
        self.root.bind("<Up>", lambda _e: self.move_selection(-1))
        self.root.bind("<Down>", lambda _e: self.move_selection(1))
        self.root.bind("<Return>", self.enter)
        self.draw()
        self.tick()

    def size(self):
        return max(800, self.canvas.winfo_width()), max(600, self.canvas.winfo_height())

    def center_mouse(self):
        if not self.mouse_captured or sys.platform != "win32":
            return
        w, h = self.size()
        ctypes.windll.user32.SetCursorPos(self.canvas.winfo_rootx()+w//2,
                                          self.canvas.winfo_rooty()+h//2)

    def capture_mouse(self, capture):
        self.mouse_captured = capture
        self.canvas.configure(cursor="none" if capture else "")
        if capture:
            self.root.focus_force()
            self.root.after(80, self.center_mouse)
        else:
            self.keys_down.clear()

    def focus_out(self, _event=None):
        if self.mouse_captured:
            self.mouse_captured = False
            self.canvas.configure(cursor="")
            self.keys_down.clear()
            self.mouse_ads_active = False
            self.controller_lean = 0.0
            self.update_ads_state()

    def focus_in(self, _event=None):
        if self.mode == "game" and not self.mouse_captured:
            self.capture_mouse(True)

    def ads_input_scale(self):
        value = max(1.0, min(100.0, float(self.settings["ads"].get(self.scope_mode, 50))))
        optic_modifier = ADS_OPTIC_MODIFIERS.get(self.scope_mode, 0.6)
        return min(1.0, max(0.0, value*.02*optic_modifier))

    def look(self, dx, dy):
        # The configured horizontal/vertical sensitivity and Siege multiplier
        # define degrees per raw mouse count for the hipfire camera.
        unit = float(self.settings["multiplier"])
        yaw_scale = float(self.settings["hipfire_h"])*unit
        pitch_scale = float(self.settings["hipfire_v"])*unit
        if self.ads_active:
            ads_scale = self.ads_input_scale()
            yaw_scale *= ads_scale
            pitch_scale *= ads_scale
        self.camera_yaw += math.radians(dx*yaw_scale)
        self.camera_pitch = max(math.radians(-80), min(math.radians(80),
                                  self.camera_pitch-math.radians(dy*pitch_scale)))

    def project_point(self, x, y, z):
        w, h = self.size()
        base_fov = max(60.0, min(90.0, float(self.settings["fov"])))
        fov = base_fov/(2.5 if self.ads_active and self.scope_mode == "2.5x" else 1.0)
        focal = w/(2*math.tan(math.radians(fov)/2))
        # Lean moves the view sideways around the camera's local right axis.
        lean_offset = self.camera_lean*.38
        view_x = self.camera_x+math.cos(self.camera_yaw)*lean_offset
        view_z = self.camera_z-math.sin(self.camera_yaw)*lean_offset
        dx, dy, dz = x-view_x, y-self.camera_y, z-view_z
        syaw, cyaw = math.sin(self.camera_yaw), math.cos(self.camera_yaw)
        cpitch, spitch = math.cos(self.camera_pitch), math.sin(self.camera_pitch)
        depth = dx*syaw + dz*cyaw
        if depth <= 0.2:
            return None
        camera_right = dx*cyaw - dz*syaw
        camera_up = dy*cpitch - depth*spitch
        return w/2+camera_right*focal/depth, h/2-camera_up*focal/depth, depth, focal

    def project_target(self, target):
        projected = self.project_point(target["x"], target["y"], target["z"])
        if projected is None:
            return None
        x, y, depth, focal = projected
        return x, y, max(2.0, target["r"]*focal/depth), depth

    def target_under_crosshair(self):
        w, h = self.size()
        visible = []
        for target in self.targets:
            projected = self.project_target(target)
            if projected:
                x, y, radius, depth = projected
                if math.hypot(x-w/2, y-h/2) <= radius+5:
                    visible.append((depth, target))
        return min(visible, key=lambda item: item[0])[1] if visible else None

    def rect(self, x1, y1, x2, y2, color=PANEL, radius=12):
        r = max(0, min(radius, (x2-x1)/2, (y2-y1)/2))
        points = []
        for cx, cy, start in ((x2-r, y1+r, -90), (x2-r, y2-r, 0),
                              (x1+r, y2-r, 90), (x1+r, y1+r, 180)):
            for step in range(7):
                angle = math.radians(start + step*15)
                points.extend((cx+r*math.cos(angle), cy+r*math.sin(angle)))
        self.canvas.create_polygon(*points, fill=color, outline=color, smooth=True, splinesteps=8,
                                   tags=("dynamic",) if self.dynamic_render else ())

    def draw_background(self, w, h):
        colors = ("#171712", "#191813", "#1b1a14", "#1d1b15",
                  "#201d17", "#221f19", "#24211a", "#26221b")
        for i, color in enumerate(colors):
            y1, y2 = h*i/len(colors), h*(i+1)/len(colors)
            self.canvas.create_rectangle(0, y1, w, y2, fill=color, outline=color)
        for x in range(8, w, 96):
            self.canvas.create_line(x, 0, x, h, fill="#24231c", width=1)
        for y in range(8, h, 96):
            self.canvas.create_line(0, y, w, y, fill="#24231c", width=1)

    def draw_training_scene(self, w, h):
        """Render a small, original 3D practice room with painter-sorted faces."""
        faces = []
        lines = []

        def add_face(points, color, outline=""):
            projected = [self.project_point(*point) for point in points]
            if any(point is None for point in projected):
                return
            depth = sum(point[2] for point in projected)/len(projected)
            coords = [coord for point in projected for coord in point[:2]]
            faces.append((depth, coords, color, outline))

        def add_line(a, b, color, width=1):
            p1, p2 = self.project_point(*a), self.project_point(*b)
            if p1 is not None and p2 is not None:
                lines.append((p1[2]+p2[2], p1[:2], p2[:2], color, width))

        def box(x1, y1, z1, x2, y2, z2, color, side=None, top=None):
            side = side or color
            top = top or color
            # A compact 3D box: front, back, top, and two side faces.
            add_face(((x1,y1,z1),(x2,y1,z1),(x2,y2,z1),(x1,y2,z1)), color)
            add_face(((x1,y1,z2),(x2,y1,z2),(x2,y2,z2),(x1,y2,z2)), side)
            add_face(((x1,y2,z1),(x2,y2,z1),(x2,y2,z2),(x1,y2,z2)), top)
            add_face(((x1,y1,z1),(x1,y1,z2),(x1,y2,z2),(x1,y2,z1)), side)
            add_face(((x2,y1,z1),(x2,y1,z2),(x2,y2,z2),(x2,y2,z1)), color)

        # The floor, ceiling, end wall and side walls form a true perspective room.
        add_face(((-10,.02,3),(10,.02,3),(10,.02,34),(-10,.02,34)), "#39352d")
        add_face(((-10,8,3),(10,8,3),(10,8,34),(-10,8,34)), "#302e28")
        add_face(((-10,0,34),(10,0,34),(10,8,34),(-10,8,34)), "#35332c")
        add_face(((-10,0,3),(-10,0,34),(-10,8,34),(-10,8,3)), "#3b372e")
        add_face(((10,0,3),(10,0,34),(10,8,34),(10,8,3)), "#34332c")

        # Large wall panels and corner columns give the range depth and scale.
        for x in (-8,-4,0,4,8):
            box(x-.11,.2,31.7,x+.11,7.7,32.15,"#4b4639", "#38352d", "#544c3d")
        for z in (8,15,22,29):
            box(-9.92,.15,z, -9.65,7.7,z+.24,"#4a4539", "#37352e", "#554c3d")
            box(9.65,.15,z, 9.92,7.7,z+.24,"#464238", "#34332c", "#514a3d")

        # A few broad, inset acoustic panels replace the repeated bullseye pattern.
        for index, x in enumerate((-6,-2,2,6)):
            panel = "#494538" if index % 2 == 0 else "#454437"
            add_face(((x-1.55,1.1,33.7),(x+1.55,1.1,33.7),
                      (x+1.55,6.8,33.7),(x-1.55,6.8,33.7)), panel, "#625944")
            add_face(((x-1.25,6.35,33.68),(x+1.25,6.35,33.68),
                      (x+1.25,6.48,33.68),(x-1.25,6.48,33.68)), "#8c7955")

        # Simple overhead fixtures and floor lane boundaries use world coordinates.
        for x in (-6,-2,2,6):
            add_face(((x-.35,7.96,7),(x+.35,7.96,7),(x+.35,7.96,12),(x-.35,7.96,12)),
                     "#8b7958")
        for x in (-3.2,3.2):
            add_line((x,.035,3),(x,.035,31),"#5c5648",2)
        for z in (8,14,21,28):
            add_line((-3,.04,z),(3,.04,z),"#615840",2)
        for z in (7,15,23):
            box(-.08,.02,z, .08,.035,z+.8, "#aa8d5c", "#8b7550", "#c0a16b")

        # Sort faces far-to-near so the room has simple, efficient depth ordering.
        for _depth, coords, color, outline in sorted(faces, key=lambda item: item[0], reverse=True):
            self.canvas.create_polygon(*coords, fill=color, outline=outline, width=1, tags=("scene",))
        for _depth, p1, p2, color, width in sorted(lines, key=lambda item: item[0], reverse=True):
            self.canvas.create_line(*p1, *p2, fill=color, width=width, tags=("scene",))
        label = self.project_point(-8.7,7.15,31.8)
        if label is not None:
            self.canvas.create_text(label[0], label[1], text="PRACTICE ROOM  /  LANE 01",
                                    anchor="nw", fill="#c4b89f", font=("Segoe UI", 9, "bold"),
                                    tags=("scene",))

    def text(self, value, x, y, color=WHITE, size=16, bold=False, anchor="nw"):
        self.canvas.create_text(x, y, text=str(value), fill=color,
                                font=("Segoe UI", size, "bold" if bold else "normal"), anchor=anchor,
                                tags=("dynamic",) if self.dynamic_render else ())

    def header(self, title, subtitle=""):
        self.text(title, 38, 25, WHITE, 30, True)
        self.text(subtitle, 40, 75, MUTED, 12)
        self.canvas.create_line(40, 101, min(self.size()[0]-40, 650), 101, fill=TEAL, width=2,
                                tags=("dynamic",) if self.dynamic_render else ())

    def add_button(self, x1, y1, x2, y2, label, action, active=False):
        self.rect(x1, y1, x2, y2, "#4b3f2d" if active else PANEL2, 9)
        self.canvas.create_line(x1+12, y1+4, x2-12, y1+4,
                                fill=TEAL if active else "#494437", width=2)
        self.text(label, (x1+x2)/2, (y1+y2)/2, WHITE, 13, True, "center")
        self.hitboxes.append((x1, y1, x2, y2, action))

    def draw_menu_backdrop(self, w, h):
        """Warm practice-room backdrop with restrained wood tones."""
        self.canvas.create_rectangle(0, 0, w, h, fill="#211e18", outline="")
        self.canvas.create_rectangle(0, 0, 340, h, fill="#211f19", outline="")
        self.canvas.create_rectangle(340, 0, w, h, fill="#28241d", outline="")
        self.canvas.create_line(339, 0, 339, h, fill="#514634", width=1)
        horizon_x, horizon_y = w*.72, h*.43
        floor_y = h-30
        self.canvas.create_polygon(340, floor_y, w, floor_y, horizon_x, horizon_y,
                                   fill="#30291f", outline="")
        for i in range(-4, 5):
            bottom_x = horizon_x+i*145
            self.canvas.create_line(horizon_x, horizon_y, bottom_x, floor_y,
                                    fill="#443a2b", width=1)
        for i in range(1, 6):
            ratio = (i/5)**2
            y = horizon_y+(floor_y-horizon_y)*ratio
            self.canvas.create_line(340, y, w, y, fill="#40372b", width=1)
        self.canvas.create_rectangle(365, 145, w-26, horizon_y,
                                     fill="#302a21", outline="#3c3428")
        for x in range(410, w-30, 150):
            self.canvas.create_line(x, 150, x, horizon_y-5, fill="#43392a", width=2)
        self.canvas.create_line(365, horizon_y, w-24, horizon_y,
                                fill="#806c4b", width=2)
        # Quiet wall lamps and a single paper target sit behind the menu copy.
        for x in (w*.50, w*.91):
            self.canvas.create_rectangle(x-12, 157, x+12, 176,
                                         fill="#4a4030", outline="#796647")
            self.canvas.create_polygon(x-34, 181, x+34, 181, x+90, horizon_y,
                                       x-90, horizon_y, fill="#302a21", outline="")
        tx, ty = w*.75, h*.44
        self.canvas.create_rectangle(tx-73, ty-96, tx+73, ty+96,
                                     fill="#49402f", outline="#78684c", width=2)
        self.canvas.create_rectangle(tx-58, ty-81, tx+58, ty+81,
                                     fill="#d4c5a6", outline="#a69474", width=1)
        self.canvas.create_oval(tx-31, ty-31, tx+31, ty+31,
                                outline="#ab725d", width=2)
        self.canvas.create_oval(tx-9, ty-9, tx+9, ty+9,
                                fill="#ab725d", outline="")

    def draw_key_backdrop(self, w, h):
        self.canvas.create_rectangle(0, 0, w, h, fill="#211e18", outline="")
        self.canvas.create_rectangle(0, 0, w*.49, h, fill="#26231c", outline="")
        self.canvas.create_rectangle(0, h*.72, w*.49, h, fill="#30291f", outline="")
        self.canvas.create_line(0, h*.72, w*.49, h*.72, fill="#574832", width=2)
        for x in range(45, int(w*.49), 160):
            self.canvas.create_line(x, 0, x, h*.72, fill="#302b22", width=2)
        cx, cy = w*.31, h*.68
        self.canvas.create_oval(cx-128, cy-128, cx+128, cy+128,
                                outline="#3c3529", width=2)
        self.canvas.create_oval(cx-74, cy-74, cx+74, cy+74,
                                outline="#584b36", width=2)
        self.canvas.create_line(cx-166, cy, cx-76, cy, fill="#403829", width=1)
        self.canvas.create_line(cx+76, cy, cx+166, cy, fill="#403829", width=1)

    def update_menu_animation(self, w, h):
        """Slow drifting dust motes add a little life without flashing or spinning."""
        self.canvas.delete("menu_motion")
        now = time.time()
        tag = ("menu_motion",)
        for i in range(7):
            px = 375+((i*107+now*2) % max(1, w-420))
            py = 132+((i*67-now*3) % max(1, h-310))
            radius = 1.0 if i % 3 else 1.5
            color = "#9a8663" if i % 3 == 0 else "#6c6250"
            self.canvas.create_oval(px-radius, py-radius, px+radius, py+radius,
                                    fill=color, outline="", tags=tag)

    def hitbox(self, x1, y1, x2, y2, action):
        self.hitboxes.append((x1, y1, x2, y2, action))

    def draw(self):
        if self.mode == "game":
            self.draw_game(*self.size())
            return
        self.dynamic_render = False
        self.scene_ready = False
        self.canvas.delete("all")
        self.hitboxes = []
        w, h = self.size()
        if self.mode == "menu":
            self.draw_menu_backdrop(w, h)
        elif self.mode == "key":
            self.draw_key_backdrop(w, h)
        else:
            self.draw_background(w, h)
        if self.mode == "key":
            self.text("ZENITH", 62, h*.25, TEAL, 48, True)
            self.text("AIM TRAINER", 66, h*.25+58, WHITE, 24, True)
            self.text("PRECISION PRACTICE  /  SIEGE CAMERA LAB", 69, h*.25+101, MUTED, 10, True)
            self.text("TRAIN. REFINE. REPEAT.", 69, h*.25+144, "#c5b99f", 12)
            self.text("F11  FULLSCREEN", 69, h-48, MUTED, 9, True)
            card_left, card_right = w*.55, w-48
            card_top, card_bottom = h*.19, h*.82
            self.rect(card_left, card_top, card_right, card_bottom, "#2a2720", 16)
            self.canvas.create_line(card_left+30, card_top+1, card_right-30, card_top+1,
                                    fill=TEAL, width=2)
            self.text("WELCOME TO ZENITH", card_left+34, card_top+30, TEAL, 10, True)
            self.text("Enter your access key", card_left+34, card_top+61, WHITE, 21, True)
            self.text("Your drills and local settings are ready when you are.",
                      card_left+36, card_top+96, MUTED, 10)
            self.text("ACCESS KEY", card_left+36, card_top+145, MUTED, 10, True)
            entry_width = max(260, min(420, card_right-card_left-72))
            self.canvas.create_window((card_left+card_right)/2, card_top+195,
                                      width=entry_width, height=46, window=self.key_entry)
            self.key_entry.focus_set()
            self.add_button(card_left+34, card_top+232, card_right-34, card_top+279,
                            "UNLOCK TRAINER", ("unlock",), True)
            self.text("Press Enter to continue", card_left+36, card_top+300, MUTED, 10)
            self.text("This build checks the key locally.", card_left+36, card_top+325, "#938873", 9)
            if self.key_error:
                self.text(self.key_error, card_left+36, card_top+350, RED, 10)
        elif self.mode == "menu":
            self.text("ZENITH", 25, 22, TEAL, 22, True)
            self.text("TRAINING SYSTEM", 27, 51, MUTED, 9, True)
            self.add_button(214, 20, 320, 60, f"SFX {'ON' if self.sfx_enabled else 'OFF'}", ("sound",))
            self.canvas.create_line(24, 83, 316, 83, fill="#494234", width=1)
            self.text("TRAINING PROGRAMS", 25, 99, MUTED, 10, True)
            for i, (name, desc, secs, kind) in enumerate(DRILLS):
                y = 126+i*30
                selected = i == self.selected
                self.rect(20, y, 320, y+27, "#403727" if selected else "#2b2821", 5)
                if selected:
                    self.canvas.create_rectangle(20, y+4, 23, y+23, fill=TEAL, outline="")
                self.text(name, 33, y+6, WHITE if selected else "#d0c6b4", 10, True)
                duration = f"{secs//60}M" if kind == "warmup" else f"{secs}S"
                self.text(duration, 307, y+7, TEAL if selected else MUTED, 9, True, "ne")
                self.hitbox(20, y, 320, y+27, ("select", i))
            self.add_button(22, 535, 318, 578, "START SELECTED DRILL", ("start", self.selected), True)
            self.add_button(22, 587, 318, 630, "SENSITIVITY & CONTROLLER", ("settings",))

            self.text("ZENITH'S AIM TRAINER", (340+w)/2, 42, WHITE, 32, True, "center")
            self.text("PRECISION PRACTICE  /  SIEGE CAMERA FEEL", (340+w)/2, 78,
                      MUTED, 10, True, "center")
            self.rect(w-159, 80, w-32, 110, "#302b22", 6)
            self.text("RANGE ONLINE", w-95, 95, GREEN, 9, True, "center")

            selected_drill = DRILLS[self.selected]
            self.rect(374, h-145, w-32, h-38, "#29261f", 10)
            self.canvas.create_line(391, h-127, 391, h-57, fill=TEAL, width=2)
            self.text("SELECTED DRILL", 406, h-127, MUTED, 9, True)
            self.text(selected_drill[0], 406, h-107, WHITE, 17, True)
            self.text(selected_drill[1], 406, h-78, "#c0b5a1", 10)
            self.text("Q/E LEAN  ·  B OPTIC  ·  RMB AIM  ·  CLICK FIRE",
                      406, h-54, TEAL, 9, True)
            if self.settings["controller_enabled"]:
                color = GREEN if "not detected" not in self.controller_text.lower() else MUTED
                self.text(self.controller_text, 378, 118, color, 9)
            else:
                self.text("CONTROLLER SUPPORT OFF  ·  C TO ENABLE IN SETTINGS", 378, 118, MUTED, 9)
            self.update_menu_animation(w, h)
        elif self.mode == "settings":
            self.header("SENSITIVITY & CONTROLLER", "Enter your Siege settings. Values are saved locally.")
            self.rect(35, 120, w-35, h-155)
            self.add_button(w-160, 29, w-38, 65, f"SFX {'ON' if self.sfx_enabled else 'OFF'}", ("sound",))
            rows = [("Mouse DPI", "dpi"), ("Hipfire horizontal", "hipfire_h"),
                    ("Hipfire vertical", "hipfire_v"), ("Sensitivity multiplier", "multiplier"),
                    ("FOV", "fov"), ("ADS 1.0x", "ads:1.0x"),
                    ("ADS 2.5x", "ads:2.5x"), ("ADS 3.0x", "ads:3.0x"),
                    ("Controller sensitivity", "controller_sens"), ("Controller deadzone", "deadzone")]
            self.setting_hitboxes = []
            for i, (label, key) in enumerate(rows):
                col, row = i//6, i%6
                x, y = 65+col*490, 153+row*61
                value = self.settings["ads"][key[4:]] if key.startswith("ads:") else self.settings[key]
                self.text(label, x, y, MUTED, 11)
                self.rect(x, y+20, x+420, y+51, PANEL2, 6)
                self.text(f"{value}     click to edit", x+12, y+25, WHITE, 11)
                self.setting_hitboxes.append((x, y+20, x+420, y+51, key))
            self.text(f"Controller support: {'ON' if self.settings['controller_enabled'] else 'OFF'}   [C] toggle", 65, 535, GREEN, 11)
            self.text(f"Invert controller Y: {'ON' if self.settings['invert_y'] else 'OFF'}   [I] toggle", 65, 561, MUTED, 11)
            self.text(f"Estimated hipfire distance: {estimated_cm360(self.settings['dpi'], self.settings['hipfire_h'], self.settings['multiplier']):.1f} cm / 360 (approximate)", 65, 590, BLUE, 11)
            self.text("Siege-style ADS scaling follows each optic; 50 is 0.60x for 1.0x and 0.35x for 2.5x.",
                      270, 614, MUTED, 9)
            self.add_button(65, h-75, 245, h-33, "SAVE & BACK", ("save",), True)
            self.text("Click values to edit. C controller, I invert Y, M sound.", 270, h-63, MUTED, 11)
        elif self.mode == "game":
            self.draw_game(w, h)
        elif self.mode == "results":
            self.draw_results(w, h)

    def circle(self, x, y, r, color, outline=WHITE, width=2):
        self.canvas.create_oval(x-r, y-r, x+r, y+r, fill=color, outline=outline, width=width,
                                tags=("dynamic",) if self.dynamic_render else ())

    def draw_target_3d(self, target):
        projected = self.project_target(target)
        if not projected:
            return
        x, y, radius, _depth = projected
        w, h = self.size()
        if x < -radius or x > w+radius or y < 115-radius or y > h-55+radius:
            return
        radius = min(radius, 125)
        self.circle(x, y, radius, "#a95f52", "#dca493", 2)
        self.circle(x, y, radius*.68, "#c17a66", "#e7c6b5", 1)
        self.circle(x, y, max(2, radius*.19), "#f0e4d2", "#fff7e8", 1)

    def draw_weapon(self, w, h):
        """Draw an original 3D-style carbine viewmodel in camera space."""
        tag = ("dynamic",)
        base_fov = max(60.0, min(90.0, float(self.settings["fov"])))
        focal = w/(2*math.tan(math.radians(base_fov)/2))
        cx, cy = w/2, h/2
        lean_angle = self.camera_lean*math.radians(8)
        pivot_x, pivot_y = .40, -.47
        kick = min(.10, self.recoil_y*.003)
        parts = []
        details = []

        def project(x, y, z):
            dx, dy = x-pivot_x, y-pivot_y
            x = pivot_x+dx*math.cos(lean_angle)-dy*math.sin(lean_angle)
            y = pivot_y+dx*math.sin(lean_angle)+dy*math.cos(lean_angle)+kick
            return cx+x*focal/z, cy-y*focal/z

        def face(points, color, outline="#171916"):
            screen = [project(*point) for point in points]
            depth = sum(point[2] for point in points)/len(points)
            parts.append((depth, screen, color, outline))

        def box(x1, y1, z1, x2, y2, z2, color, top, side):
            faces = (
                ((x1,y1,z1),(x2,y1,z1),(x2,y2,z1),(x1,y2,z1),color),
                ((x1,y2,z1),(x2,y2,z1),(x2,y2,z2),(x1,y2,z2),top),
                ((x2,y1,z1),(x2,y1,z2),(x2,y2,z2),(x2,y2,z1),side),
                ((x1,y1,z1),(x1,y1,z2),(x1,y2,z2),(x1,y2,z1),side),
            )
            for points in faces:
                face(points[:4], points[4])

        def line(a, b, color, width=1):
            p1, p2 = project(*a), project(*b)
            details.append(("line", p1, p2, color, width))

        def lens(x, y, z, rx, ry, outline, width=2):
            px, py = project(x, y, z)
            oval = (px-focal*rx/z, py-focal*ry/z, px+focal*rx/z, py+focal*ry/z)
            details.append(("oval", oval, outline, width))

        # Compact adjustable stock, receiver, grip, and curved magazine.
        box(.31,-.47,.67, .52,-.30,.96, "#333630", "#55564d", "#292b27")
        box(.31,-.30,.72, .49,-.23,.95, "#484940", "#5b5c52", "#363831")
        box(.28,-.37,.92, .43,-.16,1.38, "#3c3e38", "#56574e", "#2d302b")
        box(.30,-.44,.96, .40,-.36,1.34, "#30322e", "#484a42", "#252724")
        box(.35,-.68,1.00, .46,-.41,1.24, "#292b27", "#41433b", "#20221f")
        box(.26,-.65,1.13, .37,-.42,1.36, "#30322e", "#48483f", "#242622")
        # Forward handguard and barrel taper toward the center of the view.
        box(.17,-.25,1.30, .35,-.10,1.98, "#41433c", "#5b5b50", "#30332e")
        box(.21,-.18,1.90, .26,-.13,2.35, "#55574f", "#6b6b60", "#393b35")
        box(.19,-.22,2.32, .28,-.11,2.45, "#292b27", "#41433c", "#1d1f1c")
        # A raised top rail with short cross-ribs gives the model a clear silhouette.
        box(.205,-.105,1.00, .31,-.065,1.99, "#4b4d46", "#626259", "#31332f")
        for z in (1.06,1.17,1.28,1.39,1.50,1.61,1.72,1.83,1.94):
            line((.20,-.064,z),(.315,-.064,z),"#727166",1)
        # Three-sided inset slots, a charging handle, pins, and trigger guard.
        for z in (1.43,1.57,1.71,1.85):
            line((.35,-.215,z),(.35,-.145,z),"#252722",2)
            line((.35,-.205,z+.035),(.35,-.155,z+.035),"#777668",1)
        line((.43,-.22,1.19),(.47,-.22,1.19),"#a19880",2)
        line((.41,-.33,1.12),(.47,-.33,1.12),"#1c1e1b",3)
        line((.44,-.34,1.12),(.45,-.39,1.12),"#a99a7b",1)
        for x, y, z in ((.31,-.30,1.03),(.39,-.30,1.28),(.33,-.39,1.31),(.47,-.34,.86)):
            px, py = project(x,y,z)
            r = max(1.5, focal*.009/z)
            details.append(("pin", (px-r,py-r,px+r,py+r)))
        # The rail carries a holographic sight or a compact fixed-power prism optic.
        box(.205,-.065,1.38, .315,-.015,1.76, "#343631", "#55564d", "#282a26")
        if self.scope_mode == "1.0x":
            box(.205,-.005,1.48, .232,.135,1.73, "#4b4d46", "#68695d", "#30332e")
            box(.288,-.005,1.48, .315,.135,1.73, "#464840", "#626258", "#2d302b")
            box(.228,.105,1.48, .292,.135,1.73, "#55564d", "#737064", "#383a34")
            face(((.232,.005,1.475),(.288,.005,1.475),(.288,.105,1.475),(.232,.105,1.475)),
                 "#44453f", "#827c6e")
            lens(.26,.055,1.474,.027,.040,"#b87865",1)
        else:
            box(.215,.005,1.42, .305,.125,1.52, "#41433d", "#5d5d53", "#2d302b")
            box(.205,.005,1.51, .315,.145,1.78, "#45473f", "#626257", "#30322d")
            box(.195,.015,1.76, .325,.155,1.88, "#3c3e38", "#57584e", "#292b27")
            box(.225,.025,1.36, .295,.115,1.44, "#353731", "#4c4d44", "#252723")
            lens(.26,.085,1.355,.038,.047,"#b5a78b",2)
            lens(.26,.085,1.885,.066,.064,"#8e8067",2)

        for _depth, screen, color, outline in sorted(parts, key=lambda item:item[0], reverse=True):
            coords = [coordinate for point in screen for coordinate in point]
            self.canvas.create_polygon(*coords, fill=color, outline=outline, width=1, tags=tag)
        for detail in details:
            if detail[0] == "line":
                _, p1, p2, color, width = detail
                self.canvas.create_line(*p1, *p2, fill=color, width=width, tags=tag)
            elif detail[0] == "oval":
                _, coords, outline, width = detail
                self.canvas.create_oval(*coords, outline=outline, width=width, tags=tag)
            else:
                self.canvas.create_oval(*detail[1], fill="#a69a7f", outline="#242622",
                                        width=1, tags=tag)
        self.text("R4-C INSPIRED  /  ORIGINAL MODEL", w-240, h-54, "#c0b49b", 9, True)

    def draw_scope_overlay(self, w, h):
        if not self.ads_active:
            return
        cx, cy = w/2, h/2
        tag = ("dynamic",)
        if self.scope_mode == "1.0x":
            # Holographic-style ring reticle with the weapon hidden in ADS.
            radius = 45
            self.canvas.create_oval(cx-radius, cy-radius, cx+radius, cy+radius,
                                    outline="#282722", width=5, tags=tag)
            self.canvas.create_oval(cx-radius, cy-radius, cx+radius, cy+radius,
                                    outline="#ba9b69", width=1, tags=tag)
            self.canvas.create_line(cx, cy-radius-13, cx, cy-radius+2,
                                    fill="#c78972", width=2, tags=tag)
            self.canvas.create_line(cx, cy+radius-2, cx, cy+radius+13,
                                    fill="#c78972", width=2, tags=tag)
            self.canvas.create_line(cx-radius-13, cy, cx-radius+2, cy,
                                    fill="#c78972", width=2, tags=tag)
            self.canvas.create_line(cx+radius-2, cy, cx+radius+13, cy,
                                    fill="#c78972", width=2, tags=tag)
            self.canvas.create_oval(cx-3, cy-3, cx+3, cy+3,
                                    fill="#c78972", outline="", tags=tag)
        else:
            # ACOG-style circular prism sight with a restrained chevron reticle.
            radius = min(h*.40, w*.34)
            self.canvas.create_oval(cx-radius, cy-radius, cx+radius, cy+radius,
                                    outline="#211f1a", width=27, tags=tag)
            self.canvas.create_oval(cx-radius+15, cy-radius+15, cx+radius-15, cy+radius-15,
                                    outline="#79694e", width=2, tags=tag)
            self.canvas.create_line(cx, cy-radius+20, cx, cy-18,
                                    fill="#b57661", width=2, tags=tag)
            self.canvas.create_polygon(cx, cy-8, cx-8, cy+7, cx+8, cy+7,
                                       fill="#b57661", outline="", tags=tag)
            self.canvas.create_line(cx, cy+9, cx, cy+31,
                                    fill="#b57661", width=1, tags=tag)
            for offset, half_width in ((34,9),(52,14),(74,20)):
                self.canvas.create_line(cx-half_width, cy+offset, cx+half_width, cy+offset,
                                        fill="#9a795d", width=1, tags=tag)

    def draw_world_floor(self, w, h):
        fov = max(60.0, min(90.0, float(self.settings["fov"])))
        focal = w/(2*math.tan(math.radians(fov)/2))
        horizon = max(145, min(h-85, h/2+focal*math.tan(self.camera_pitch)))
        self.canvas.create_rectangle(36, 126, w-36, h-66, fill="#29271f", outline="")
        self.canvas.create_polygon(36, horizon, w-36, horizon, w-36, h-66,
                                   36, h-66, fill="#302a21", outline="")
        center = w/2-math.tan(self.camera_yaw)*focal
        for offset in range(-7, 8):
            bottom_x = w/2 + offset*110
            self.canvas.create_line(center+offset*2, horizon, bottom_x, h-66, fill="#433b2e", width=1)
        for i in range(1, 9):
            ratio = (i/8)**2
            y = horizon + (h-66-horizon)*ratio
            self.canvas.create_line(36, y, w-36, y, fill="#433b2e", width=1)
        self.canvas.create_line(36, horizon, w-36, horizon, fill="#8c7855", width=2)

    def draw_game(self, w, h):
        now = time.time()
        camera_changed = False
        if self.scene_camera is not None:
            yaw_delta = abs((self.camera_yaw-self.scene_camera[0]+math.pi) % (2*math.pi)-math.pi)
            pitch_delta = abs(self.camera_pitch-self.scene_camera[1])
            lean_delta = abs(self.camera_lean-self.scene_camera[2])
            optics_changed = self.scene_camera[3:] != (self.ads_active, self.scope_mode, self.settings["fov"])
            camera_changed = max(yaw_delta, pitch_delta) > math.radians(.75) or lean_delta > .04 or optics_changed
        refresh_scene = (not self.scene_ready or self.scene_size != (w, h) or
                         (camera_changed and now-self.scene_last_update >= .025))
        if refresh_scene:
            self.canvas.delete("all")
            self.draw_background(w, h)
            self.draw_training_scene(w, h)
            self.scene_ready = True
            self.scene_size = (w, h)
            self.scene_camera = (self.camera_yaw, self.camera_pitch, self.camera_lean,
                                 self.ads_active, self.scope_mode, self.settings["fov"])
            self.scene_last_update = now
        self.canvas.delete("dynamic")
        self.dynamic_render = True
        remaining = max(0, self.duration - (time.time()-self.started))
        self.header(self.drill[0].upper(), self.drill[1])
        self.text(f"TIME {remaining:05.1f}s", w-205, 38, BLUE, 18, True)
        self.text(f"FPS {self.fps_value}", w-105, 72, MUTED, 10)
        self.text(f"SCORE {self.score}     HITS {self.hits}     MISSES {self.misses}     STREAK {self.streak}", 40, 100, WHITE, 12)
        optic_name = "HOLO" if self.scope_mode == "1.0x" else "ACOG"
        aim_label = f"ADS {self.ads_input_scale():.2f}x" if self.ads_active else "HIPFIRE"
        lean_label = "LEAN Q/E · L3/R3" if self.camera_lean == 0 else ("LEAN LEFT" if self.camera_lean < 0 else "LEAN RIGHT")
        self.text(f"{optic_name} {self.scope_mode}  ·  {aim_label}  ·  B SWITCH  ·  {lean_label}",
                  40, 128, TEAL if self.ads_active else MUTED, 10, True)
        if self.drill[3] == "reaction" and self.reaction_ready and time.time() >= self.reaction_ready and not self.reaction_start:
            self.reaction_start = time.time()
            self.targets = [self.new_target(radius=.48, centered=True)]
        if self.drill[3] == "reaction" and not self.reaction_start:
            self.text("WAIT FOR THE TARGET", w/2, h/2, WHITE, 20, True, "center")
        for target in sorted(self.targets, key=lambda item: item["z"], reverse=True):
            self.draw_target_3d(target)
        if not self.ads_active:
            self.draw_weapon(w, h)
        self.draw_scope_overlay(w, h)
        cx, cy = w/2, h/2
        crosshair = TEAL if self.drill[3] != "recoil" or not self.recoil_active else "#e0bd79"
        if not self.ads_active:
            self.canvas.create_line(cx-12, cy, cx-4, cy, fill=crosshair, width=2, tags=("dynamic",))
            self.canvas.create_line(cx+4, cy, cx+12, cy, fill=crosshair, width=2, tags=("dynamic",))
            self.canvas.create_line(cx, cy-12, cx, cy-4, fill=crosshair, width=2, tags=("dynamic",))
            self.canvas.create_line(cx, cy+4, cx, cy+12, fill=crosshair, width=2, tags=("dynamic",))
            self.canvas.create_oval(cx-2, cy-2, cx+2, cy+2, fill=WHITE, outline="", tags=("dynamic",))
        if self.drill[3] == "recoil":
            progress = min(1.0, self.recoil_shot_count/24)
            self.rect(w-250, 91, w-45, 105, "#3b3428", 6)
            self.rect(w-250, 91, w-250+205*progress, 105, TEAL if progress < 1 else PURPLE, 6)
            self.text(f"BURST {self.recoil_shot_count:02d}/24", w-250, 72, MUTED, 10)
        for particle in self.particles:
            x, y, life, color = particle[:4]
            radius = max(1, int(life/3))
            self.canvas.create_oval(x-radius, y-radius, x+radius, y+radius,
                                    fill=color, outline="", tags=("dynamic",))
        footer = "WASD move · Q/E or L3/R3 lean · B optic · RMB/LT aim · click/A/RT fire · ESC menu"
        self.text(footer, 45, h-42, MUTED, 11)
        self.dynamic_render = False

    def draw_results(self, w, h):
        self.header("DRILL COMPLETE", self.drill[0])
        self.rect(w/2-260, 170, w/2+260, 560)
        accuracy = self.hits/(self.hits+self.misses)*100 if self.hits+self.misses else 0
        values = [("Score", self.score), ("Hits", self.hits), ("Misses", self.misses),
                  ("Accuracy", f"{accuracy:.1f}%"), ("Best streak", self.best)]
        if self.reaction_times:
            values.append(("Average reaction", f"{sum(self.reaction_times)/len(self.reaction_times):.0f} ms"))
        for i, (label, value) in enumerate(values):
            self.text(label, w/2-190, 205+i*44, MUTED, 15)
            self.text(value, w/2+80, 205+i*44, WHITE, 15, True)
        self.add_button(w/2-205, 500, w/2-15, 542, "RUN AGAIN", ("again",), True)
        self.add_button(w/2+15, 500, w/2+205, 542, "BACK TO DRILLS", ("menu",))

    def target_size(self):
        return {"Microshot": .22, "Precision": .16, "Gridshot": .72, "Sixshot": .45}.get(self.drill[0], .5)

    def new_target(self, radius=None, centered=False):
        radius = radius or self.target_size()
        x = self.camera_x if centered else self.camera_x+random.uniform(-5.5, 5.5)
        y = self.camera_y if centered else self.camera_y+random.uniform(-2.2, 2.2)
        z = self.camera_z+(12 if centered else random.uniform(9, 24))
        return {"x": x, "y": y, "z": z, "r": radius}

    def start_drill(self, drill):
        self.drill = drill
        self.mode = "game"
        self.camera_x = self.camera_z = 0.0
        self.camera_y = 1.65
        self.camera_yaw = self.camera_pitch = 0.0
        self.camera_lean = self.controller_lean = 0.0
        self.mouse_ads_active = self.controller_ads_active = self.ads_active = False
        self.capture_mouse(True)
        self.targets = []
        self.score = self.hits = self.misses = self.streak = self.best = 0
        self.reaction_times = []
        self.duration = drill[2]
        self.started = time.time()
        self.reaction_start = 0
        self.reaction_ready = time.time()+random.uniform(1.5, 3.5) if drill[3] == "reaction" else 0
        self.recoil_active = False
        self.recoil_shot_count = 0
        self.recoil_x = self.recoil_y = 0.0
        self.recoil_last_shot = 0.0
        self.recoil_impacts = []
        self.particles = []
        self.reaction_start = 0
        if drill[0] == "Sixshot":
            self.targets = [self.new_target() for _ in range(6)]
        elif drill[3] in ("click", "warmup"):
            self.targets = [self.new_target()]
        elif drill[3] == "track":
            target = self.new_target(radius=.55, centered=True)
            target.update(vx=2.0, vy=0.55)
            self.targets = [target]
        elif drill[3] == "recoil":
            self.targets = [self.new_target(radius=.62, centered=True)]

    def register_hit(self, x=None, y=None):
        self.hits += 1
        self.score += 10 if self.drill[3] == "track" else 100
        self.streak += 1
        self.best = max(self.best, self.streak)
        if x is not None and y is not None:
            self.spawn_particles(x, y)
        self.play_sound(True)

    def spawn_particles(self, x, y):
        palette = (TEAL, PURPLE, WHITE, BLUE)
        for _ in range(6):
            self.particles.append([x, y, random.uniform(6, 12), random.choice(palette),
                                   random.uniform(-3.5, 3.5), random.uniform(-3.5, 3.5)])

    def play_sound(self, hit):
        if self.sfx_enabled and winsound:
            try:
                alias = "SystemAsterisk" if hit else "SystemExclamation"
                winsound.PlaySound(alias, winsound.SND_ALIAS | winsound.SND_ASYNC | winsound.SND_NOSTOP)
            except RuntimeError:
                pass

    def begin_recoil(self):
        self.recoil_active = True
        self.recoil_shot_count = 0
        self.recoil_x = self.recoil_y = 0.0
        self.recoil_last_shot = 0.0
        self.recoil_impacts = []

    def recoil_shot(self):
        if self.recoil_shot_count >= 24:
            self.recoil_active = False
            return
        horizontal = (0, 1, 1, -1, -2, 0, 2, 1, -1, -2, 1, 2,
                      -1, -2, 1, 2, 0, -2, 1, 2, -1, -2, 1, 0)
        i = self.recoil_shot_count
        self.recoil_x += horizontal[i] * 0.10
        kick = 0.72 + (i % 4) * 0.12
        self.recoil_y += kick
        self.recoil_shot_count += 1
        self.fire(self.size()[0]/2, self.size()[1]/2)
        self.camera_yaw += math.radians(horizontal[i]*0.10)
        self.camera_pitch = min(math.radians(80), self.camera_pitch+math.radians(kick))
        if self.recoil_shot_count >= 24:
            self.recoil_active = False

    def fire(self, x, y):
        if self.mode != "game":
            return
        target = self.target_under_crosshair()
        cx, cy = self.size()[0]/2, self.size()[1]/2
        if self.drill[3] == "reaction":
            if self.reaction_start and target:
                self.reaction_times.append((time.time()-self.reaction_start)*1000)
                self.register_hit(cx, cy)
                self.reaction_start = 0
                self.targets = []
                self.reaction_ready = time.time()+random.uniform(1.2, 2.8)
            else:
                self.misses += 1
                self.streak = 0
                self.play_sound(False)
                if self.reaction_start:
                    self.reaction_start = 0
                    self.targets = []
                    self.reaction_ready = time.time()+random.uniform(1.2, 2.8)
        else:
            if target:
                self.register_hit(cx, cy)
                if self.drill[3] in ("recoil", "track"):
                    pass
                elif self.drill[0] == "Sixshot":
                    self.targets.remove(target)
                    if not self.targets:
                        self.targets = [self.new_target() for _ in range(6)]
                elif self.drill[3] == "warmup":
                    self.targets = [self.new_target(random.choice((.20, .32, .46, .62)))]
                else:
                    self.targets = [self.new_target()]
            else:
                self.misses += 1
                self.streak = 0
                self.play_sound(False)

    def click(self, event):
        if self.mode == "game":
            if self.drill[3] == "recoil":
                self.begin_recoil()
            else:
                self.fire(event.x, event.y)
        elif self.mode == "settings":
            for x1, y1, x2, y2, action in self.hitboxes:
                if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                    self.action(action)
                    break
            else:
                for x1, y1, x2, y2, key in self.setting_hitboxes:
                    if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                        old = self.settings["ads"][key[4:]] if key.startswith("ads:") else self.settings[key]
                        limits = {"dpi": (100, 50000), "hipfire_h": (1, 100), "hipfire_v": (1, 100),
                                  "multiplier": (0.00001, 0.1), "fov": (60, 90),
                                  "controller_sens": (1, 100), "deadzone": (0, 95)}
                        low, high = (1, 100) if key.startswith("ads:") else limits[key]
                        value = simpledialog.askstring("Edit setting",
                                                       f"{key.replace('_', ' ').replace('ads:', 'ADS ')} ({low:g}–{high:g}):",
                                                       initialvalue=str(old), parent=self.root)
                        if value is not None:
                            try:
                                parsed = float(value) if key == "multiplier" or key.startswith("ads:") else int(value)
                                if not low <= parsed <= high:
                                    raise ValueError
                                if key.startswith("ads:"):
                                    self.settings["ads"][key[4:]] = parsed
                                else:
                                    self.settings[key] = parsed
                            except ValueError:
                                messagebox.showerror("Invalid value", "Use a value within the range shown in the prompt.", parent=self.root)
                        break
        else:
            for x1, y1, x2, y2, action in self.hitboxes:
                if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                    self.action(action)
                    break
        self.draw()

    def mouse_release(self, _event=None):
        if self.mode == "game" and self.drill[3] == "recoil":
            self.recoil_active = False

    def update_ads_state(self, redraw=False):
        active = self.mouse_ads_active or self.controller_ads_active
        changed = active != self.ads_active
        self.ads_active = active
        if changed and redraw and self.mode == "game":
            self.draw()

    def aim_press(self, _event=None):
        if self.mode == "game":
            self.mouse_ads_active = True
            self.update_ads_state(redraw=True)

    def aim_release(self, _event=None):
        self.mouse_ads_active = False
        self.update_ads_state(redraw=True)

    def toggle_scope(self, redraw=True):
        self.scope_mode = "2.5x" if self.scope_mode == "1.0x" else "1.0x"
        if redraw and self.mode == "game":
            self.draw()

    def mouse_motion(self, event):
        if self.mode == "game" and self.mouse_captured:
            w, h = self.size()
            dx, dy = event.x-w/2, event.y-h/2
            if dx or dy:
                self.look(dx, dy)
                self.center_mouse()

    def action(self, action):
        if action[0] == "select": self.selected = action[1]
        elif action[0] == "unlock": self.enter()
        elif action[0] == "start": self.start_drill(DRILLS[action[1]])
        elif action[0] == "settings": self.mode = "settings"
        elif action[0] == "save":
            save_settings(self.settings)
            self.mode = "menu"
        elif action[0] == "again": self.start_drill(self.drill)
        elif action[0] == "menu": self.mode = "menu"
        elif action[0] == "sound": self.sfx_enabled = not self.sfx_enabled

    def wheel(self, event):
        if self.mode == "menu":
            self.move_selection(-1 if event.delta > 0 else 1)

    def keypress(self, event):
        key = event.keysym.lower()
        if self.mode == "game" and key == "b":
            if key not in self.keys_down:
                self.keys_down.add(key)
                self.toggle_scope()
        elif self.mode == "game" and key in ("w", "a", "s", "d", "q", "e", "shift"):
            self.keys_down.add(key)
        elif event.char.lower() == "m" and self.mode in ("menu", "settings", "game"):
            self.sfx_enabled = not self.sfx_enabled
            self.draw()
        elif self.mode == "menu" and event.char.lower() == "s":
            self.mode = "settings"
            self.draw()
        elif self.mode == "settings" and event.char.lower() in ("c", "i"):
            key = "controller_enabled" if event.char.lower() == "c" else "invert_y"
            self.settings[key] = not self.settings[key]
            self.draw()

    def key_release(self, event):
        self.keys_down.discard(event.keysym.lower())

    def enter(self, _event=None):
        if self.mode == "key":
            if self.key_var.get().strip().upper() == ACCESS_KEY:
                self.mode, self.key_error = "menu", ""
            else:
                self.key_error = "Invalid key. Check the key and try again."
                self.key_var.set("")
            self.draw()
        elif self.mode == "menu":
            self.start_drill(DRILLS[self.selected])
            self.draw()

    def move_selection(self, amount):
        if self.mode == "menu":
            self.selected = (self.selected+amount) % len(DRILLS)
            self.draw()

    def escape(self, _event=None):
        if self.mode in ("game", "settings", "results"):
            self.capture_mouse(False)
            self.mouse_ads_active = False
            self.controller_ads_active = False
            self.ads_active = False
            self.mode = "menu"
            self.draw()
        else:
            self.root.destroy()

    def toggle_fullscreen(self, _event=None):
        if self.fullscreen:
            self.fullscreen = False
            self.root.attributes("-fullscreen", False)
            self.root.geometry(self.windowed_geometry)
        else:
            self.windowed_geometry = self.root.geometry()
            self.fullscreen = True
            self.root.attributes("-fullscreen", True)
        return "break"

    def tick(self):
        tick_started = time.perf_counter()
        now = time.time()
        dt = max(0.0, min(0.05, now-self.last_frame))
        self.last_frame = now
        self.fps_frames += 1
        if now-self.fps_sample_start >= 1.0:
            self.fps_value = self.fps_frames
            self.fps_frames = 0
            self.fps_sample_start = now
        if self.mode == "game":
            forward = float(("w" in self.keys_down))-float(("s" in self.keys_down))
            strafe = float(("d" in self.keys_down))-float(("a" in self.keys_down))
            move_speed = 4.0*(1.7 if "shift" in self.keys_down else 1.0)
            self.camera_x += (math.sin(self.camera_yaw)*forward + math.cos(self.camera_yaw)*strafe)*move_speed*dt
            self.camera_z += (math.cos(self.camera_yaw)*forward - math.sin(self.camera_yaw)*strafe)*move_speed*dt
            key_lean = float("e" in self.keys_down)-float("q" in self.keys_down)
            lean_target = max(-1.0, min(1.0, key_lean+self.controller_lean))
            self.camera_lean += (lean_target-self.camera_lean)*min(1.0, dt*12)
            if self.drill[3] == "track" and self.targets:
                target = self.targets[0]
                target["x"] += target["vx"]*dt
                target["y"] += target["vy"]*dt
                if abs(target["x"]-self.camera_x) > 6:
                    target["vx"] *= -1
                if target["y"] < self.camera_y-1.8 or target["y"] > self.camera_y+1.8:
                    target["vy"] *= -1
        if self.mode == "game" and self.settings["controller_enabled"]:
            state = self.controller.read()
            if state:
                self.controller_text = "Controller detected (stick clicks lean, LT aim, B optic, A / RT fire)"
                ax, ay, fire, aim, scope_switch, controller_lean = state
                self.controller_lean = controller_lean
                deadzone = max(0, min(95, self.settings["deadzone"]))/100
                stick_speed = self.settings["controller_sens"]*1.5
                if abs(ax) > deadzone:
                    self.camera_yaw += math.radians(ax*stick_speed*dt)
                if abs(ay) > deadzone:
                    self.camera_pitch += math.radians(ay*stick_speed*dt*(-1 if not self.settings["invert_y"] else 1))
                    self.camera_pitch = max(math.radians(-80), min(math.radians(80), self.camera_pitch))
                self.controller_ads_active = bool(aim)
                self.update_ads_state()
                if scope_switch and not self.last_scope_toggle:
                    self.toggle_scope(redraw=False)
                self.last_scope_toggle = scope_switch
                if self.drill[3] == "recoil":
                    if fire and not self.last_controller_fire:
                        self.begin_recoil()
                    self.recoil_active = bool(fire and self.recoil_shot_count < 24)
                elif fire and not self.last_controller_fire:
                    self.fire(self.size()[0]/2, self.size()[1]/2)
                self.last_controller_fire = fire
            else:
                self.controller_text = "Xbox-compatible controller not detected"
                self.last_controller_fire = False
                self.controller_ads_active = False
                self.controller_lean = 0.0
                self.last_scope_toggle = False
                self.update_ads_state()
        elif self.mode == "game":
            self.controller_lean = 0.0
        if self.mode == "game" and self.drill[3] == "recoil" and self.recoil_active and now-self.recoil_last_shot >= 0.13:
            self.recoil_shot()
            self.recoil_last_shot = now
        self.last_particle_update = now
        for p in self.particles:
            p[0] += p[4]*dt*35
            p[1] += p[5]*dt*35
            p[2] -= dt*30
        self.particles = [p for p in self.particles if p[2] > 0]
        if self.mode == "game" and now-self.started >= self.duration:
            self.capture_mouse(False)
            self.recoil_active = False
            self.mode = "results"
            self.draw()
        elif self.mode == "game":
            self.draw_game(*self.size())
        elif self.mode == "menu":
            self.update_menu_animation(*self.size())
        if self.mode == "game":
            frame_budget_ms = 1000/TARGET_FPS
            elapsed_ms = (time.perf_counter()-tick_started)*1000
            self.root.after(max(1, round(frame_budget_ms-elapsed_ms)), self.tick)
        else:
            self.root.after(50, self.tick)


if __name__ == "__main__":
    app_root = tk.Tk()
    Trainer(app_root)
    app_root.mainloop()
