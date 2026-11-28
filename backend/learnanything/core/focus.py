#turns the computers do not disturb on and off where the system lets a program do it, with fixed commands only
import platform
import shutil
import subprocess

macOn = "Learn Anything Focus On"
macOff = "Learn Anything Focus Off"
osNames = {"Darwin": "macos", "Linux": "linux", "Windows": "windows"}
waitSeconds = 10
macSetup = (f"Make two Shortcuts named \"{macOn}\" (Set Focus: Do Not Disturb, On) and \"{macOff}\" (Turn Off), "
            "then study mode silences notifications for you.")
linuxSetup = "Notifications can be silenced on GNOME desktops only."
windowsSetup = "Turn on Focus assist yourself; Windows does not let apps do it."


#the name of this operating system in the apps words
def osName():
    return osNames.get(platform.system(), "other")


#the output of a command, None when it fails or takes too long
def runText(command, run):
    try:
        done = run(command, capture_output=True, text=True, timeout=waitSeconds)
    except (OSError, subprocess.SubprocessError) as e:
        print(f"Focus command failed {command[0]} {e}")
        return None
    if done.returncode != 0:
        print(f"Focus command returned {done.returncode} {command[0]}")
        return None
    return done.stdout or ""


#true when both shortcuts of study mode exist on this mac
def macReady(run):
    listed = runText(["shortcuts", "list"], run)
    if listed is None:
        return False
    names = []
    for line in listed.splitlines():
        names.append(line.strip())
    return macOn in names and macOff in names


#the command that switches notifications, or None and the reason when this computer cannot
def focusCommand(system, on, which, run):
    if system == "macos":
        if which("shortcuts") is None:
            return None, macSetup
        if not macReady(run):
            return None, macSetup
        name = macOff
        if on:
            name = macOn
        return ["shortcuts", "run", name], ""
    if system == "linux":
        if which("gsettings") is None:
            return None, linuxSetup
        value = "true"
        if on:
            value = "false"
        return ["gsettings", "set", "org.gnome.desktop.notifications", "show-banners", value], ""
    if system == "windows":
        return None, windowsSetup
    return None, "This system cannot be silenced from the app."


#switch do not disturb, the answer says if it worked and what the learner can do if not
def setFocus(on, system=None, which=shutil.which, run=subprocess.run):
    if system is None:
        system = osName()
    command, setup = focusCommand(system, on, which, run)
    if command is None:
        return {"ok": False, "supported": False, "os": system, "setup": setup}
    output = runText(command, run)
    if output is None:
        return {"ok": False, "supported": True, "os": system, "setup": "The system did not accept the change."}
    return {"ok": True, "supported": True, "os": system, "setup": ""}
