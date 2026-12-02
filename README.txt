ZENITH'S AIM TRAINER — PYTHON 3.15 BUILD

This edition replaces Pygame with Tkinter, which is included with standard
Windows Python installations. The trainer's drills and warmups, sensitivity
settings, local access-key screen, scores, and controller options are kept.

ACCESS KEY
R6-Y6AYD-YNSHJ-31DRG-V8HIB

This is a simple offline access gate for this personal build. It does not
contact a server and is not secure commercial licensing.

BUILD A WINDOWS EXE
1. Install Python 3.15 for Windows from python.org. Include the Python Launcher.
2. Extract this folder somewhere you can write files.
3. Double-click build_exe.bat and allow it to install PyInstaller.
4. When it says Build complete, open dist and run R6_Aim_Trainer.exe.

The build script uses Python 3.15 and PyInstaller 6.21 or newer. PyInstaller
must build on Windows to produce a Windows EXE. The EXE is a one-file app and
does not need Python on the computer where it is run.

FEATURES
- Gridshot, Microshot, Sixshot, Flickshot, Switch Track, Reaction, Smooth
  Tracking, Strafe Tracking, Precision, Recoil Control, and 5/10/15 minute
  warmups.
- First-person mouse-look camera with WASD movement and a centered crosshair.
- Switchable 1.0x holographic-style and 2.5x ACOG-style optics (B on keyboard
  or controller); hold right mouse button or left trigger to aim down sights.
- The carbine model hides while aiming; the matching optic reticle fills the
  center of the view.
- Lean left/right with Q/E or by pressing the left/right stick on a controller.
- An original, detailed 3D-style carbine viewmodel appears during drills, with
  a custom stock, receiver, handguard, magazine, rail details, and optics.
- DPI, Siege hipfire horizontal/vertical sensitivity, multiplier, FOV, and ADS
  zoom reference fields for the available optics. ADS 1.5x and 2.0x have been
  removed. Selecting 2.5x changes the camera zoom while aiming.
- ADS mouse movement uses Siege's documented per-optic modifier formula.
  With ADS set to 50, this build applies 0.60x for 1.0x and 0.35x for 2.5x;
  adjust each ADS value separately in Settings.
- Approximate hipfire cm/360 readout.
- Controller stick movement, A/right-trigger firing, deadzone, and invert-Y.
- Local score, accuracy, streak, and reaction-time results.
- Lightweight projected-3D practice room with world-space targets, muted
  timber and olive panels, soft lights, lane markings, and hit particles.
- Redesigned Zenith menu with a left-side drill selector and subtle drifting
  dust motes instead of spinning background graphics.
- The window opens up to 1440×900 when the display allows it. Press F11 for
  fullscreen. Drill rendering targets up to 144 updates per second; actual FPS
  depends on the PC and display.

RECOIL CONTROL
Choose Recoil Control, then hold the left mouse button or controller A/right
trigger to fire a 24-shot burst. Pull the mouse down or the controller stick
down to counter the simulated camera climb. Each burst contributes to the
drill score. Press M or use the SFX button to toggle sound effects.

SENSITIVITY CALIBRATION
Enter the DPI, horizontal/vertical hipfire sensitivities, multiplier, and FOV
used in Siege. The first-person camera applies the configured hipfire
sensitivity and multiplier to mouse-look. The cm/360 readout uses the same
settings. Siege documents the relationship between hipfire input, the
multiplier, and horizontal/vertical sensitivity in its [FOV and Input
Sensitivity article](https://www.ubisoft.com/en-us/game/rainbow-six/siege/news-updates/6kY6b5JByBY3P6vQWWinla/fov-and-input-sensitivity).

For the closest physical 1:1 feel, use Windows pointer speed 6/11 and turn off
"Enhance pointer precision" (mouse acceleration). Windows pointer processing
can otherwise change how cursor movement maps to camera movement.

CONTROLLER
Connect an Xbox-compatible XInput controller before or after starting the
trainer. The left stick moves the in-game aim point. A or the right trigger
fires. Adjust deadzone to reduce drift. Other controller types may not expose
the XInput interface and may not be detected by this build.

CONTROLS
Menu: Up/Down selects, Enter starts, S opens settings, Esc exits.
Settings: click a value to edit it; C toggles controller, I toggles inverted Y,
and M toggles sound effects. Press F11 to toggle fullscreen.
During drills: move the mouse to look, use WASD to move, press Q/E to lean left
and right, right-click to aim, press B to switch between 1.0x and 2.5x, and
click to fire at the crosshair.
The R4-C-inspired viewmodel is custom vector artwork for this trainer. The
controller's left stick looks around, clicking the left/right sticks leans,
left trigger aims, B switches optic, and A/right trigger fires. Esc returns to
the menu.

Settings are stored in %LOCALAPPDATA%\R6AimTrainer\settings.json.
