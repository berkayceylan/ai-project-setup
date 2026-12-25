# Rust desktop

Identify the first supported operating system, the windowing or UI toolkit, and the expected distribution format. Read Cargo manifests, the toolchain declaration if present, and platform-specific build files. Record which native libraries, display server, or SDK the first milestone needs.

Inspect Cargo and the selected Rust toolchain. Research the toolkit's native requirements and packaging support. Look for host skills or integrations for GUI inspection or release packaging when those operations are needed.

1. Read workspace metadata and confirm which crate owns the application entry point.
2. Run the existing targeted build or check. For a GUI milestone, launch a minimal window on the intended platform.
3. Exercise an unsigned local packaging path if distribution is part of the milestone.

Give UI, application logic, and packaging tasks disjoint paths. Assign the workspace manifest, lockfile, and shared interfaces to one owner.
