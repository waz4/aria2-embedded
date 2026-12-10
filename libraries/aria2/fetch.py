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

# Fetched again when patches/ changes, so a pull that adds or changes a patch
# takes effect without deleting upstream/ by hand.
import hashlib
digest = hashlib.sha1()
patches = os.path.join(here, "patches")
for name in sorted(os.listdir(patches)):
    if name.endswith(".patch"):
        digest.update(name.encode())
        with open(os.path.join(patches, name), "rb") as f:
            digest.update(f.read())
stamp = os.path.join(here, "upstream", ".a2e-patches")
want = digest.hexdigest()
have = open(stamp).read().strip() if os.path.isfile(stamp) else ""

if not os.path.isfile(os.path.join(here, "upstream", "src", "Makefile.am")) or have != want:
    print("aria2-embedded: fetching and patching aria2")
    subprocess.check_call(["sh", os.path.join(here, "fetch_aria2.sh")])
    with open(stamp, "w") as f:
        f.write(want + "\n")
