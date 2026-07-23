"""
Canvas Unused Files Organization Script (Fixed)

This script:
1. Loads `audit_report.json`.
2. Displays the list of unused files identified by the audit.
3. In Dry-Run mode (default): Simulates moving files without altering Canvas.
4. In Live mode (--live): 
   a. Checks for (or creates) a folder named 'NOT_USED' in the course root.
   b. Updates the parent_folder_id for selected unused files using .update() 
      or re-fetching through the course API.
"""

import argparse
import json
import os
from dotenv import load_dotenv
from canvasapi import Canvas
from canvasapi.exceptions import CanvasException

REPORT_FILE = "audit_report.json"
TARGET_FOLDER_NAME = "NOT_USED"

# ============================================================
# 1. CLI ARGUMENT PARSER SETUP
# ============================================================
parser = argparse.ArgumentParser(
    description="Canvas File Organizer Tool with Dry-Run Safety Guard."
)
parser.add_argument(
    "--live",
    action="store_true",
    help="Execute live file moves on Canvas. (Default: False / Dry Run)",
)
args = parser.parse_args()

IS_LIVE = args.live

print("==================================================")
if IS_LIVE:
    print("⚠️  MODE: LIVE EXECUTION (Files WILL be moved in Canvas)")
else:
    print("🛡️  MODE: DRY-RUN (Read-only simulation. Use --live to execute changes)")
print("==================================================")

# ============================================================
# 2. LOAD AUDIT REPORT & PROMPT SELECTION
# ============================================================
if not os.path.exists(REPORT_FILE):
    raise FileNotFoundError(
        f"Could not find `{REPORT_FILE}`. Please run `02_audit_dependencies.py` first."
    )

with open(REPORT_FILE, "r", encoding="utf-8") as f:
    audit_data = json.load(f)

unused_files = audit_data.get("unused_items", {}).get("files", [])

if not unused_files:
    print("\n🎉 No unused files found in the audit report! Nothing to organize.")
    exit(0)

print(f"\n📋 Found {len(unused_files)} unused file(s):\n")
for idx, file_obj in enumerate(unused_files, 1):
    print(f"   [{idx}] Name: {file_obj['display_name']} (ID: {file_obj['id']})")

print("\nChoose an action:")
print("  [A] Move ALL listed unused files to the 'NOT_USED' folder")
print("  [S] Select SPECIFIC files to move (e.g., 1, 3, 5)")
print("  [Q] Quit / Do nothing")

choice = input("\nEnter your choice (A/S/Q): ").strip().upper()

files_to_move = []

if choice == "A":
    files_to_move = unused_files
elif choice == "S":
    selected_indices = input("Enter file numbers separated by commas (e.g., 1, 2, 4): ").strip()
    try:
        indices = [int(i.strip()) for i in selected_indices.split(",") if i.strip()]
        files_to_move = [unused_files[i - 1] for i in indices if 0 < i <= len(unused_files)]
    except (ValueError, IndexError):
        print("❌ Invalid input selection. Aborting.")
        exit(1)
else:
    print("👋 Exiting with no actions taken.")
    exit(0)

if not files_to_move:
    print("⚠️ No files selected. Exiting.")
    exit(0)

# ============================================================
# 3. EXECUTION (DRY RUN VS LIVE)
# ============================================================
if not IS_LIVE:
    print(f"\n🛡️ [DRY RUN] Would move {len(files_to_move)} file(s) into folder '{TARGET_FOLDER_NAME}':")
    for f_obj in files_to_move:
        print(f"   - {f_obj['display_name']} (ID: {f_obj['id']})")
    print("\n💡 To execute these moves on Canvas, run:")
    print("   python 04_organize_files.py --live")

else:
    load_dotenv()
    CANVAS_URL = os.getenv("CANVAS_URL")
    CANVAS_TOKEN = os.getenv("CANVAS_TOKEN")
    COURSE_ID = int(os.getenv("COURSE_ID"))

    confirm = input(
        f"\n⚠️ ARE YOU SURE you want to move {len(files_to_move)} file(s) to '{TARGET_FOLDER_NAME}' in Course {COURSE_ID}? (type 'YES' to confirm): "
    ).strip()

    if confirm != "YES":
        print("❌ Action canceled by user.")
        exit(0)

    print(f"\n🔗 Connecting to Canvas at {CANVAS_URL}...")
    canvas = Canvas(CANVAS_URL, CANVAS_TOKEN)
    course = canvas.get_course(COURSE_ID)

    # --------------------------------------------------------
    # Target Folder Resolution
    # --------------------------------------------------------
    print(f"📂 Searching for target folder: '{TARGET_FOLDER_NAME}'...")
    target_folder = None
    
    for folder in course.get_folders():
        if folder.name == TARGET_FOLDER_NAME:
            target_folder = folder
            break

    if target_folder:
        print(f"  ✓ Found existing folder (ID: {target_folder.id})")
    else:
        print("  ℹ️ Folder not found. Creating it in course root...")
        try:
            target_folder = course.create_folder(TARGET_FOLDER_NAME, hidden_for_user=True)
            print(f"  ✅ Created new folder '{TARGET_FOLDER_NAME}' (ID: {target_folder.id})")
        except CanvasException as e:
            print(f"❌ Failed to create folder: {e}")
            exit(1)

    # --------------------------------------------------------
    # Move the Files using file.update()
    # --------------------------------------------------------
    moved_count = 0
    skipped_count = 0
    
    print("\n📦 Moving files...")
    for f_obj in files_to_move:
        if f_obj.get('folder_id') == target_folder.id:
            print(f"  ⏭️ Skipped: '{f_obj['display_name']}' is already in '{TARGET_FOLDER_NAME}'")
            skipped_count += 1
            continue

        try:
            canvas_file = course.get_file(f_obj["id"])
            # Update parent_folder_id via the standard update() method
            canvas_file.update(parent_folder_id=target_folder.id)
            print(f"  ✅ Moved: {f_obj['display_name']}")
            moved_count += 1
        except Exception as err:
            # Fallback attempt via custom endpoint payload if direct attribute fails
            try:
                canvas_file = course.get_file(f_obj["id"])
                canvas_file.update(file={'parent_folder_id': target_folder.id})
                print(f"  ✅ Moved (via dict payload): {f_obj['display_name']}")
                moved_count += 1
            except Exception as err_fallback:
                print(f"  ❌ Failed to move {f_obj['display_name']}: {err_fallback}")

    print(f"\n🎉 Successfully moved {moved_count} file(s) ({skipped_count} already there).")