# Game development

Identify the engine, target platform, input methods, and first playable scene or loop. For Godot, inspect `project.godot`, the entry scene, and any export presets. Confirm which scenes and assets are shared before dividing work.

Check whether the intended engine CLI and editor are available. Research headless test and export support, plus scene inspection or asset pipeline integrations when the milestone needs them. Confirm compatibility with the project's configuration.

When asset intake is slow, give the owner a recommendation for each distinct job. Compare the total time to one usable item, including corrections.

- **Finding candidates.** Compare manual search with an authorized catalog, API, MCP or local index. Check what source, version and rights metadata survive. A shortlist still needs an exact license check and the project's approvals.
- **Preparing a model.** Compare direct import with a local editor or scripted conversion on a working copy. For example, use Blender to check scale, pivot and materials, then export and inspect the scene in the target engine. Keep a ready-to-use file as it is if conversion adds no value. Recheck adaptations in the target build.

Respect any requirement for externally sourced assets. Preserve originals. Keep temporary geometry and unapproved assets out of release inputs. Separate the intake trial from the playable proof below.

1. Load a disposable copy headlessly and capture parse or import errors.
2. Launch the entry scene interactively and exercise the first input or gameplay loop.
3. Test the target export separately if it is required.

Assign scene, script, and art bundles by path. Keep project settings, input mappings, import configuration, and shared scene interfaces with one owner.
