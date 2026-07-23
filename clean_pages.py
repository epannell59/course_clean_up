"""
Canvas Unused Pages Cleanup Script

This script:
1. Loads `audit_report.json`.
2. Displays the list of unused pages identified by the audit.
3. In Dry-Run mode (default): Simulates the deletion process without altering Canvas.
4. In Live mode (--live): Prompts for confirmation and deletes selected/all unused pages via API.
"""

import argparse
import json
import os
from dotenv import load_dotenv
from canvasapi import Canvas

REPORT_FILE = "audit_report.json"

# ============================================================
# 1. CLI ARGUMENT PARSER SETUP
# ============================================================
parser = argparse.ArgumentParser(
    description="Canvas Page Cleanup Tool with Dry-Run Safety Guard."
)
parser.add_argument(
    "--live",
    action="store_true",
    help="Execute live deletions on Canvas. (Default: False / Dry Run)",
)
args = parser.parse_args()

IS_LIVE = args.live

print("==================================================")
if IS_LIVE:
    print("⚠️  MODE: LIVE EXECUTION (Unused pages WILL be deleted from Canvas)")
else:
    print("🛡️  MODE: DRY-RUN (Read-only simulation. Use --live to execute changes)")
print("==================================================")

# ============================================================
# 2. LOAD AUDIT REPORT & ENVIRONMENT
# ============================================================
if not os.path.exists(REPORT_FILE):
    raise FileNotFoundError(
        f"Could not find `{REPORT_FILE}`. Please run `02_audit_dependencies.py` first."
    )

with open(REPORT_FILE, "r", encoding="utf-8") as f:
    audit_data = json.load(f)

unused_pages = audit_data.get("unused_items", {}).get("pages", [])

if not unused_pages:
    print("\n🎉 No unused pages found in the audit report! Nothing to clean up.")
    exit(0)

print(f"\n📋 Found {len(unused_pages)} unused page(s):\n")
for idx, page in enumerate(unused_pages, 1):
    print(f"   [{idx}] Title: {page['title']}")
    print(f"       URL Slug: {page['url']}\n")

# ============================================================
# 3. INTERACTIVE SELECTION
# ============================================================
print("Choose an action:")
print("  [A] Delete ALL listed unused pages")
print("  [S] Select SPECIFIC pages to delete (e.g., 1, 3, 5)")
print("  [Q] Quit / Do nothing")

choice = input("\nEnter your choice (A/S/Q): ").strip().upper()

pages_to_delete = []

if choice == "A":
    pages_to_delete = unused_pages
elif choice == "S":
    selected_indices = input("Enter page numbers separated by commas (e.g., 1, 2, 4): ").strip()
    try:
        indices = [int(i.strip()) for i in selected_indices.split(",") if i.strip()]
        pages_to_delete = [unused_pages[i - 1] for i in indices if 0 < i <= len(unused_pages)]
    except (ValueError, IndexError):
        print("❌ Invalid input selection. Aborting.")
        exit(1)
else:
    print("👋 Exiting with no actions taken.")
    exit(0)

if not pages_to_delete:
    print("⚠️ No pages selected for deletion. Exiting.")
    exit(0)

# ============================================================
# 4. EXECUTION (DRY RUN VS LIVE)
# ============================================================
if not IS_LIVE:
    print(f"\n🛡️ [DRY RUN] Would delete {len(pages_to_delete)} page(s):")
    for p in pages_to_delete:
        print(f"   - {p['title']} ({p['url']})")
    print("\n💡 To execute these deletions on Canvas, run:")
    print("   python 03_clean_pages.py --live")

else:
    # Environment & Connection for Live API Call
    load_dotenv()
    CANVAS_URL = os.getenv("CANVAS_URL")
    CANVAS_TOKEN = os.getenv("CANVAS_TOKEN")
    COURSE_ID = int(os.getenv("COURSE_ID"))

    confirm = input(
        f"\n⚠️ ARE YOU SURE you want to permanently delete {len(pages_to_delete)} page(s) from Course {COURSE_ID}? (type 'YES' to confirm): "
    ).strip()

    if confirm != "YES":
        print("❌ Action canceled by user.")
        exit(0)

    print(f"\n🔗 Connecting to Canvas at {CANVAS_URL}...")
    canvas = Canvas(CANVAS_URL, CANVAS_TOKEN)
    course = canvas.get_course(COURSE_ID)

    deleted_count = 0
    for p in pages_to_delete:
        try:
            canvas_page = course.get_page(p["url"])
            canvas_page.delete()
            print(f"  ✅ Deleted: {p['title']} ({p['url']})")
            deleted_count += 1
        except Exception as err:
            print(f"  ❌ Failed to delete {p['title']}: {err}")

    print(f"\n🎉 Successfully deleted {deleted_count} out of {len(pages_to_delete)} page(s).")