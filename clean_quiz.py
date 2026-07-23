"""
Canvas Unused Quizzes Cleanup Script

This script:
1. Loads `audit_report.json`.
2. Displays the list of unlinked/unused quizzes identified by the audit.
3. In Dry-Run mode (default): Simulates the deletion process without altering Canvas.
4. In Live mode (--live): Prompts for confirmation and deletes selected/all unused quizzes via API.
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
    description="Canvas Quiz Cleanup Tool with Dry-Run Safety Guard."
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
    print("⚠️  MODE: LIVE EXECUTION (Unused quizzes WILL be deleted from Canvas)")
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

unused_quizzes = audit_data.get("unused_items", {}).get("quizzes", [])

if not unused_quizzes:
    print("\n🎉 No unused quizzes found in the audit report! Nothing to clean up.")
    exit(0)

print(f"\n📋 Found {len(unused_quizzes)} unused/unlinked quiz(zes):\n")
for idx, quiz in enumerate(unused_quizzes, 1):
    print(f"   [{idx}] Title: {quiz['title']}")
    print(f"       ID: {quiz['id']}\n")

# ============================================================
# 3. INTERACTIVE SELECTION
# ============================================================
print("Choose an action:")
print("  [A] Delete ALL listed unused quizzes")
print("  [S] Select SPECIFIC quizzes to delete (e.g., 1, 3)")
print("  [Q] Quit / Do nothing")

choice = input("\nEnter your choice (A/S/Q): ").strip().upper()

quizzes_to_delete = []

if choice == "A":
    quizzes_to_delete = unused_quizzes
elif choice == "S":
    selected_indices = input("Enter quiz numbers separated by commas (e.g., 1, 2): ").strip()
    try:
        indices = [int(i.strip()) for i in selected_indices.split(",") if i.strip()]
        quizzes_to_delete = [unused_quizzes[i - 1] for i in indices if 0 < i <= len(unused_quizzes)]
    except (ValueError, IndexError):
        print("❌ Invalid input selection. Aborting.")
        exit(1)
else:
    print("👋 Exiting with no actions taken.")
    exit(0)

if not quizzes_to_delete:
    print("⚠️ No quizzes selected for deletion. Exiting.")
    exit(0)

# ============================================================
# 4. EXECUTION (DRY RUN VS LIVE)
# ============================================================
if not IS_LIVE:
    print(f"\n🛡️ [DRY RUN] Would delete {len(quizzes_to_delete)} quiz(zes):")
    for q in quizzes_to_delete:
        print(f"   - {q['title']} (ID: {q['id']})")
    print("\n💡 To execute these deletions on Canvas, run:")
    print("   python 05_clean_quizzes.py --live")

else:
    load_dotenv()
    CANVAS_URL = os.getenv("CANVAS_URL")
    CANVAS_TOKEN = os.getenv("CANVAS_TOKEN")
    COURSE_ID = int(os.getenv("COURSE_ID"))

    confirm = input(
        f"\n⚠️ ARE YOU SURE you want to permanently delete {len(quizzes_to_delete)} quiz(zes) from Course {COURSE_ID}? (type 'YES' to confirm): "
    ).strip()

    if confirm != "YES":
        print("❌ Action canceled by user.")
        exit(0)

    print(f"\n🔗 Connecting to Canvas at {CANVAS_URL}...")
    canvas = Canvas(CANVAS_URL, CANVAS_TOKEN)
    course = canvas.get_course(COURSE_ID)

    deleted_count = 0
    for q in quizzes_to_delete:
        try:
            canvas_quiz = course.get_quiz(q["id"])
            canvas_quiz.delete()
            print(f"  ✅ Deleted: {q['title']} (ID: {q['id']})")
            deleted_count += 1
        except Exception as err:
            print(f"  ❌ Failed to delete {q['title']}: {err}")

    print(f"\n🎉 Successfully deleted {deleted_count} out of {len(quizzes_to_delete)} quiz(zes).")