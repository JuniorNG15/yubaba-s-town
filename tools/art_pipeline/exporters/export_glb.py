"""Export the active Blender scene, with its materials and animation clips."""

import argparse
from pathlib import Path
import sys

import bpy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    destination = args.output.resolve()
    if destination.suffix.lower() != ".glb":
        parser.error("l’extension de sortie doit être .glb")
    if destination.exists():
        parser.error("choisir une nouvelle sortie pour préserver l’export existant")
    if not bpy.data.filepath:
        parser.error("ouvrir un fichier .blend source avant l’export")
    if not any(obj.type == "MESH" for obj in bpy.context.scene.objects):
        parser.error("la scène active ne contient aucun maillage")
    destination.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.gltf(
        filepath=str(destination), export_format="GLB", export_yup=True,
        use_active_scene=True, export_animations=True,
        export_extras=True, export_cameras=False, export_lights=False,
    )
    if result != {"FINISHED"} or not destination.is_file():
        raise RuntimeError(f"échec d’export GLB pour {destination}")


if __name__ == "__main__":
    main()
