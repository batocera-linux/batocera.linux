#!/usr/bin/env python3

# todo:
# image.infos without genimage.cfg and vice and versa

from pathlib import Path
import yaml
import json
import sys

def images_info_to_board_line(filepath: Path) -> str:
    res = []
    path = Path(filepath)
  
    with open(path, 'r', encoding='utf-8') as f:
        data = yaml.safe_load(f)

    if len(data["images"]) == 0:
        raise Exception("no image found for infos file")
    for image in data["images"]:
        if len(image["hardwares"]) == 0:
            raise Exception("no hardware found for board")
        for hardware in image["hardwares"]:
            path = filepath.relative_to("board/batocera").parent
            res.append({"arch": f"{image["name"]}",
                        "path": f"{path}",
                        "family": f"{image["family"]}",
                        "name": f"{hardware["name"]}",
                        "vendor": f"{hardware["vendor"]}",
                        "type": f"{hardware["type"]}",
                        })
    return res

def get_prefered(img1, img2):
    prefs = {
        "broadcom/bcm2836": {"broadcom/bcm2837"},
        "amlogic/s905/tvbox": {"amlogic/s905/p201": {}, "amlogic/s905/minix-neo-u1": {}},
        "rockchip/rk3326/rk3326": {"rockchip/rk3326/mainline"}
    }
    if img1["path"] in prefs and img2["path"] in prefs[img1["path"]]:
        return img2
    if img2["path"] in prefs and img1["path"] in prefs[img2["path"]]:
        return img1
    return None

images_infos = list(Path("board").rglob("image.infos"))
genimages    = list(Path("board").rglob("genimage.cfg"))

# check 1-1 between image.infos and genimage.cfg
images_infos_dict = {}
for x in images_infos:
    images_infos_dict[Path(x).parent] = {}
genimages_dict = {}
for x in genimages:
    genimages_dict[Path(x).parent] = {}
for x in images_infos_dict:
    if x not in genimages_dict:
        print(f"ERROR: image.infos without genimage.cfg ({x})", file=sys.stderr)
for x in genimages_dict:
    if x not in images_infos_dict:
        print(f"ERROR: genimage.cfg without image.infos ({x})", file=sys.stderr)

all = []
for images_info in images_infos:
    all.extend(images_info_to_board_line(images_info))

# check duplicates by name
all_cleaned = {}
for img in all:
    if img["name"] in all_cleaned:
        pref = get_prefered(img, all_cleaned[img["name"]])
        if pref is None:
            print(f"ERROR: duplicated image for ({img["name"]}: {img["path"]}, {all_cleaned[img["name"]]["path"]})", file=sys.stderr)
        else:
            print(f"WARNING: duplicated image for ({img["name"]}: {img["path"]}, {all_cleaned[img["name"]]["path"]}) : choose {pref["path"]}", file=sys.stderr)
            all_cleaned[img["name"]] = pref
    else:
        all_cleaned[img["name"]] = img
all = list(all_cleaned.values())

# id
n = 1
for x, obj in enumerate(all):
    all[x]["id"] = n
    #all[x]["doc"] = ""
    #all[x]["labeled"] = False
    n = n+1

print(json.dumps({"boards": all}, indent=2))
