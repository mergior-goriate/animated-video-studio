# 3D Scene Editor

The local 3D scene editor is a browser-based Three.js interface served by a small Python standard-library API. It is an optional authoring tool and does not change the existing 2D, 2.5D, timeline or FFmpeg workflows.

## Start

Requirements: Python 3.10+ and a current Blender installation (only required for native .blend export). The viewport loads Three.js modules from jsDelivr, so the browser needs internet access for the initial module download.

From the repository root:

```bash
python scripts/scene_editor_server.py
```

Open http://127.0.0.1:8765. The service binds to localhost only. Use Ctrl+C to stop it.

On systems where Blender is not on PATH, set its executable explicitly:

```bash
# Linux
BLENDER_BIN=/usr/bin/blender python scripts/scene_editor_server.py

# Windows PowerShell
$env:BLENDER_BIN = "C:\\Program Files\\Blender Foundation\\Blender 4.5\\blender.exe"
python scripts/scene_editor_server.py
```

## Editor functions

- Create primitive meshes and quick assemblies (tree, table, chair, vehicle, house, lamp).
- Import GLB/glTF, select objects in the viewport, and use translate/rotate/scale gizmos.
- Edit numeric transforms, names, base colour, roughness and metallic value.
- Adjust hemisphere and key lighting, add point lights, duplicate and delete objects.
- Save a JSON scene description and export GLB directly in the browser.
- Send the GLB to Blender and save a native .blend file in `projects/scene-editor/`.

## Object-level environment rigging

The Blender bridge imports the GLB, creates a dedicated `AVS Environment` collection and creates an Empty controller for each imported mesh while retaining the existing parent hierarchy. Optional name-based controls recognise doors/hinges and wheels. The bridge can add idle or turntable keyframes. This is object-level rigging: it supports moving set pieces, props, doors and wheels independently.

It does **not** automatically generate a character armature, skinning weights, deform bones, collision physics, or semantically correct hinge pivots for arbitrary geometry. Hinge and wheel recognition relies on descriptive object names and should be reviewed in Blender. Mesh deformation requires a separate topology-aware rigging workflow.

## Output and safety

- JSON projects and .blend files are written beneath `projects/scene-editor/`.
- The API accepts only local requests and refuses non-local bind addresses.
- The API validates the GLB signature and applies a request-size limit. Treat imported models as untrusted assets and review them before production use.
- Blender is invoked as a separate background process with a 10-minute timeout. The bridge returns an explicit error if Blender is unavailable or the save fails.

## Validation

Run the syntax and integration-contract tests:

```bash
python -m unittest tests.test_scene_editor -v
```

For an end-to-end check, start the editor, add a cube and a vehicle, export GLB, then use **Criar .blend**. Open the generated file in Blender and inspect the `AVS Environment` collection, object controllers, materials, camera and lights. Blender/GLB round-trip validation must be performed on a machine with Blender installed.
