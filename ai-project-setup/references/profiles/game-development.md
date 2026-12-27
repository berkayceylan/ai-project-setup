# Game development

Identify the engine, target platform, input methods, and first playable scene or loop. For Godot, inspect `project.godot`, the entry scene, and any export presets. Confirm which scenes and assets are shared before dividing work.

Check whether the intended engine CLI and editor are available. Research headless test and export support, plus scene inspection or asset pipeline integrations when the milestone needs them. Confirm compatibility with the project's configuration.

When sourcing art matters, compare manual search with current catalog, API or MCP options. Check what metadata survives download and how the team will link the exact revision to its source, permitted use, review and import. Consider local Blender preparation, conversion or checks even if the brief mentions only finding assets. Respect any requirement to use externally sourced models. Keep temporary geometry and unapproved assets out of release inputs.

1. Load a disposable copy headlessly and capture parse or import errors.
2. Launch the entry scene interactively and exercise the first input or gameplay loop.
3. Test the target export separately if it is required.

Assign scene, script, and art bundles by path. Keep project settings, input mappings, import configuration, and shared scene interfaces with one owner.
