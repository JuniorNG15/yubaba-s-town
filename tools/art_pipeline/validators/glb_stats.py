"""Show the exported geometry budget for a triangulated GLB 2.0."""

import argparse
import json
from pathlib import Path
import struct


def statistics(path):
    with path.open("rb") as handle:
        header = handle.read(12)
        if len(header) != 12:
            raise ValueError("en-tête incomplet")
        magic, version, size = struct.unpack("<4sII", header)
        if magic != b"glTF" or version != 2 or size != path.stat().st_size:
            raise ValueError("en-tête GLB 2.0 invalide")
        chunk_header = handle.read(8)
        if len(chunk_header) != 8:
            raise ValueError("bloc JSON absent")
        length, chunk_type = struct.unpack("<I4s", chunk_header)
        if chunk_type != b"JSON" or length > size - 20 or length % 4:
            raise ValueError("bloc JSON invalide")
        model = json.loads(handle.read(length))
    triangles = 0
    surfaces = 0
    accessors = model.get("accessors", [])
    for mesh in model.get("meshes", []):
        for primitive in mesh["primitives"]:
            if primitive.get("mode", 4) != 4:
                raise ValueError("primitive non triangulée")
            accessor = primitive.get("indices", primitive["attributes"]["POSITION"])
            count = accessors[accessor]["count"]
            if count % 3:
                raise ValueError("nombre de sommets ou d’indices non divisible par trois")
            triangles += count // 3
            surfaces += 1
    if surfaces == 0:
        raise ValueError("aucune surface exportée")
    return {
        "fichier": path.name, "octets": size, "surfaces_glb": surfaces,
        "triangles_maillages_uniques": triangles,
        "materiaux": len(model.get("materials", [])),
        "textures": len(model.get("textures", [])),
        "squelettes": len(model.get("skins", [])),
        "animations": [a.get("name", "") for a in model.get("animations", [])],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("glb", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        result = [statistics(path) for path in args.glb]
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        parser.exit(1, f"GLB invalide — {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
