#!/usr/bin/env python3
"""
Namma Space - Competition Submission Packager
Creates a clean, validated distribution zip for competition submission.
"""

import os
import sys
import zipfile
from pathlib import Path

def main():
    base_dir = Path(r"C:\Namma Space")
    dist_dir = base_dir / "dist"
    dist_dir.mkdir(exist_ok=True)
    zip_path = dist_dir / "namma_space_competition_package.zip"

    print("=" * 60)
    print(" NAMMA SPACE - PACKAGING COMPETITION SUBMISSION")
    print(f" Target ZIP: {zip_path}")
    print("=" * 60)

    # Validate scene first
    sys.path.insert(0, str(base_dir / "scripts"))
    import validate_scene
    if not validate_scene.validate_scene():
        print("[ERROR] Validation failed. Aborting packaging.")
        sys.exit(1)

    included_patterns = [
        "scene/manifest.json",
        "scene/visual/living_model.glb",
        "scene/visual/living_lod0.splat",
        "scene/visual/living_lod1.splat",
        "scene/reports/*.json",
        "viewer/**/*",
        "reports/*.pdf",
        "reports/*.md",
        "reports/competition_verification/*.png",
        "reports/competition_verification/*.jpg",
        "SOP_DATA_COLLECTION.md",
        "README.md",
        "THIRD_PARTY.md",
        "start_viewer.bat",
        "start_viewer.sh"
    ]

    files_to_zip = []
    for pattern in included_patterns:
        matches = list(base_dir.glob(pattern))
        for m in matches:
            if m.is_file():
                rel_path = m.relative_to(base_dir)
                files_to_zip.append((m, rel_path))

    # Remove duplicates
    files_to_zip = sorted(list(set(files_to_zip)), key=lambda x: str(x[1]))

    print(f"\nCompressing {len(files_to_zip)} files into {zip_path.name}...")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for abs_p, rel_p in files_to_zip:
            zf.write(abs_p, arcname=str(rel_p))

    zip_size_mb = os.path.getsize(zip_path) / (1024 * 1024)
    print("=" * 60)
    print(f" SUCCESS: Packaging complete!")
    print(f" Output: {zip_path}")
    print(f" Total Files: {len(files_to_zip)}")
    print(f" Archive Size: {zip_size_mb:.2f} MiB")
    print("=" * 60)

if __name__ == "__main__":
    main()
