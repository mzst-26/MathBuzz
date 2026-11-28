#detects the operating system, the package managers, the memory and who runs the app
import ctypes
import os
import platform
import shutil
import subprocess
import sys

#the package managers looked for, in the order a recipe prefers them
managerNames = ("brew", "winget", "apt", "dnf", "pacman", "uv")
managerCommands = {"brew": "brew", "winget": "winget", "apt": "apt-get", "dnf": "dnf", "pacman": "pacman", "uv": "uv"}
osNames = {"Darwin": "macos", "Linux": "linux", "Windows": "windows"}


#the machine the installer runs on, every field can be given so tests can pretend to be any machine
class Env:

    def __init__(self, osName, managers, memoryGb, dataDir, isRoot=False, arch="x86_64", pythonExe=None,
                 ollamaUrl="http://127.0.0.1:11434", which=None):
        self.os = osName
        self.managers = tuple(managers)
        self.memoryGb = memoryGb
        self.dataDir = dataDir
        self.isRoot = isRoot
        self.arch = arch
        if pythonExe is None:
            pythonExe = sys.executable
        self.pythonExe = pythonExe
        self.ollamaUrl = ollamaUrl
        #the function that finds a command on the path
        if which is None:
            which = shutil.which
        self.which = which

    #true when a package manager is available
    def has(self, name):
        return name in self.managers

    #the folder of the portable programs the app installed itself
    def runtimesDir(self):
        return self.dataDir / "runtimes"

    #the public form shown in the catalogue
    def public(self):
        return {"os": self.os, "arch": self.arch, "managers": list(self.managers), "memoryGb": self.memoryGb,
                "isRoot": self.isRoot}


#total memory in gigabytes on macOS
def memoryMac():
    result = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, check=False)
    return int(result.stdout.strip()) / 1e9


#total memory in gigabytes on Linux
def memoryLinux():
    with open("/proc/meminfo", encoding="utf-8") as f:
        for line in f:
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) * 1024 / 1e9
    return 0.0


#the structure the Windows memory call fills in
class MemoryStatus(ctypes.Structure):
    #rule 0: ctypes reads this exact name
    _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("totalPhys", ctypes.c_ulonglong),
                ("availPhys", ctypes.c_ulonglong), ("totalPage", ctypes.c_ulonglong),
                ("availPage", ctypes.c_ulonglong), ("totalVirtual", ctypes.c_ulonglong),
                ("availVirtual", ctypes.c_ulonglong), ("availExtended", ctypes.c_ulonglong)]


#total memory in gigabytes on Windows
def memoryWindows():
    status = MemoryStatus()
    status.length = ctypes.sizeof(MemoryStatus)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    return status.totalPhys / 1e9


#total memory of this machine in gigabytes, 0 when it cannot be read
def detectMemory(osName):
    try:
        if osName == "macos":
            return round(memoryMac(), 1)
        if osName == "linux":
            return round(memoryLinux(), 1)
        if osName == "windows":
            return round(memoryWindows(), 1)
    except (OSError, ValueError, AttributeError):
        return 0.0
    return 0.0


#true when the app runs with administrator rights
def detectRoot(osName):
    if osName == "windows":
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except AttributeError:
            return False
    return hasattr(os, "geteuid") and os.geteuid() == 0


#look at this machine, the data folder is where portable programs and models marker files live
def detectEnv(dataDir, ollamaUrl="http://127.0.0.1:11434", which=None):
    if which is None:
        which = shutil.which
    osName = osNames.get(platform.system(), "linux")
    found = []
    for name in managerNames:
        if which(managerCommands[name]):
            found.append(name)
    return Env(osName, found, detectMemory(osName), dataDir, isRoot=detectRoot(osName), arch=platform.machine(),
               ollamaUrl=ollamaUrl, which=which)
