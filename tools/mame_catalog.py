# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 pomegd (original contributions)
"""Export NAOMI cartridge metadata from the installed MAME executable."""
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET


def catalog(exe):
    def run(*args):
        return subprocess.check_output([exe, *args]).decode("utf8")
    names = [line.split()[0] for line in run("-listsource").splitlines()
             if line.endswith("sega/naomi.cpp")]
    machines = ET.fromstring(run("-listxml", *names))
    sets = {}
    for machine in machines.findall("machine"):
        if machine.get("name") not in names:
            continue
        files = []
        for r in machine.findall("rom[@region='rom_board']"):
            files.append(dict(name=r.get("name"), offset=int(r.get("offset"), 16),
                              size=int(r.get("size")), crc32=r.get("crc"), sha1=r.get("sha1"),
                              status=r.get("status","good")))
        if files:
            device = machine.find("device_ref[@tag=':rom_board']")
            sets[machine.get("name")] = dict(title=machine.findtext("description"),
                board=device.get("name") if device is not None else "", files=files)
            pic=machine.find("rom[@region='pic_readout']")
            if pic is not None:
                sets[machine.get("name")]["pic"]=pic.get("name")
    assert sets and "mvsc2" in sets
    return dict(version=run("-version").strip(), sets=sets)


if __name__ == "__main__":
    data = catalog(sys.argv[1])
    output = Path("build/mame_naomi.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(data["version"], len(data["sets"]))
