# PlatformIO runs this before it builds the library: the first time, it fetches
# aria2 at the pinned commit and applies patches/ (fetch_aria2.sh), so a plain
# `pio run` works from a fresh clone.
import os, subprocess
Import("env")

try:
    Import("pio_lib_builder")
    here = pio_lib_builder.path
except Exception:
    here = os.getcwd()

if not os.path.isfile(os.path.join(here, "upstream", "src", "Makefile.am")):
    print("aria2-embedded: fetching aria2 (once)")
    subprocess.check_call(["sh", os.path.join(here, "fetch_aria2.sh")])
