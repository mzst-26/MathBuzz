#before a download the app measures the internet speed and reads the battery, so it can estimate time and power
import platform
import re
import subprocess
import time

import httpx

speedUrl = "https://speed.cloudflare.com/__down?bytes=25000000"
speedSeconds = 4.0
battPattern = re.compile(r"(\d+)%;\s*([a-zA-Z ]+);")


#megabits per second from bytes and seconds, None when nothing was measured
def megabits(byteCount, seconds):
    if seconds <= 0 or byteCount <= 0:
        return None
    return round(byteCount * 8 / seconds / 1000000, 1)


#download for a few seconds and return the speed, the client can be given so tests need no network
async def measureSpeed(client=None, url=speedUrl, limit=speedSeconds):
    own = client is None
    if own:
        client = httpx.AsyncClient(timeout=limit + 4)
    got = 0
    start = time.monotonic()
    try:
        async with client.stream("GET", url) as reply:
            async for chunk in reply.aiter_bytes():
                got += len(chunk)
                if time.monotonic() - start > limit:
                    break
    except httpx.HTTPError as e:
        print(f"Speed test failed {e}")
        return None
    finally:
        if own:
            await client.aclose()
    return megabits(got, time.monotonic() - start)


#the battery level and whether it charges from the text of pmset, None without a battery
def parseBattery(text):
    found = battPattern.search(text or "")
    if found is None:
        return None
    state = found.group(2).strip().lower()
    charging = state != "discharging"
    return {"percent": int(found.group(1)), "charging": charging}


#the battery of this computer where the system tells it (macos pmset and linux sysfs)
def readBattery(run=subprocess.run, system=None):
    if system is None:
        system = platform.system()
    if system == "Darwin":
        try:
            done = run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            return None
        return parseBattery(done.stdout)
    if system == "Linux":
        try:
            with open("/sys/class/power_supply/BAT0/capacity") as f:
                percent = int(f.read().strip())
            with open("/sys/class/power_supply/BAT0/status") as f:
                status = f.read().strip().lower()
        except (OSError, ValueError):
            return None
        return {"percent": percent, "charging": status != "discharging"}
    return None
