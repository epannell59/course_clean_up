"""
Canvas Course Content Collector

This script demonstrates how to:
1. Parse --live vs dry-run flags safely via CLI.
2. Connect to Canvas using canvasapi and environment credentials.
3. Prompt the user for the home page URL slug if automatic detection fails.
4. Export course structure (Home Page, Modules, Pages, Files, Quizzes, Discussions) 
   into export.json for downstream unused-item audits.
"""

import argparse
import json
import os
from dotenv import load_dotenv
from canvasapi import Canvas

# ============================================================
# 1. CLI ARGUMENT PARSER SETUP
# ============================================================
parser = argparse.ArgumentParser(
    description="Canvas Course Exporter & Manager with Dry-Run Safety Guard."
)
parser.add_argument(
    "--live",
    action="store_true",
    help="Execute live modifications on the Canvas course. (Default: False / Dry Run)",
)
args = parser.parse_args()

IS_LIVE = args.live

print("==================================================")
if IS_LIVE:
    print("⚠️  MODE: LIVE EXECUTION (Changes WILL be applied to Canvas)")
else:
    print("🛡️  MODE: DRY-RUN (Read-only simulation. Use --live to execute changes)")
print("==================================================")

# ============================================================
# 2. ENVIRONMENT & CREDENTIAL VALIDATION
# ============================================================
load_dotenv()

CANVAS_URL = os.getenv("CANVAS_URL")
CANVAS_TOKEN = os.getenv("CANVAS_TOKEN")
COURSE_ID_STR = os.getenv("COURSE_ID")

if not all([CANVAS_URL, CANVAS_TOKEN, COURSE_ID_STR]):
    raise ValueError(
        "Missing required environment variables!\n"
        "Please ensure your secrets / .env file has:\n"
        "  - CANVAS_URL (e.g., https://your-institution.instructure.com)\n"
        "  - CANVAS_TOKEN (your API token from Canvas Settings)\n"
        "  - COURSE_ID (the course ID number, e.g., 123456)"
    )

try:
    COURSE_ID = int(COURSE_ID_STR)
except ValueError:
    raise ValueError(
        f"COURSE_ID must be a number, but got: {COURSE_ID_STR}\n"
        "Please check your environment settings."
    )

# ============================================================
# 3. CANVAS CONNECTION
# ============================================================
print(f"\n🔗 Connecting to Canvas: {CANVAS_URL}")
try:
    canvas = Canvas(CANVAS_URL, CANVAS_TOKEN)
    course = canvas.get_course(COURSE_ID)
    print(f"✅ Connected to: {course.name} (ID: {course.id})")
except Exception as e:
    print(f"❌ Failed to connect to Canvas: {e}")
    raise

# ============================================================
# 4. DATA GATHERING FOR export.json
# ============================================================
try:
    print("\n📦 Gathering course snapshot for analysis...")

    # --- Home Page / Front Page ---
    front_page_data = None
    try:
        # Attempt standard Canvas API default front page lookup
        front_page = course.get_single_page("front-page")
        front_page_data = {
            "url": getattr(front_page, "url", None),
            "title": getattr(front_page, "title", None),
            "body": getattr(front_page, "body", "") or "",
        }
        print("  ✓ Automated Front Page captured")
    except Exception:
        print("  ℹ️ Canvas API could not find an automatic default Front Page.")
        user_home_slug = input(
            "  👉 Please enter the page URL slug or page name for your Home Page (or press Enter to skip): "
        ).strip()
        
        if user_home_slug:
            try:
                # Handle full URLs if pasted by mistake
                if "/pages/" in user_home_slug:
                    user_home_slug = user_home_slug.split("/pages/")[-1].split("?")[0].split("#")[0]
                
                custom_home = course.get_page(user_home_slug)
                front_page_data = {
                    "url": getattr(custom_home, "url", None),
                    "title": getattr(custom_home, "title", None),
                    "body": getattr(custom_home, "body", "") or "",
                }
                print(f"  ✓ Custom Home Page captured (`{custom_home.title}` / `{custom_home.url}`)")
            except Exception as page_err:
                print(f"  ⚠️ Could not fetch specified Home Page '{user_home_slug}': {page_err}")

    # --- Modules & Items ---
    modules_data = []
    print("  ⏳ Fetching Modules...")
    for mod in course.get_modules():
        mod_items = []
        for item in mod.get_module_items():
            mod_items.append(
                {
                    "id": item.id,
                    "title": item.title,
                    "type": item.type,
                    "content_id": getattr(item, "content_id", None),
                    "page_url": getattr(item, "page_url", None),
                    "external_url": getattr(item, "external_url", None),
                    "url": getattr(item, "url", None),
                }
            )
        modules_data.append(
            {"id": mod.id, "name": mod.name, "items": mod_items}
        )
    print(f"  ✓ {len(modules_data)} Modules fetched")

    # --- Pages Inventory ---
    pages_data = []
    print("  ⏳ Fetching Pages...")
    for page in course.get_pages():
        full_page = course.get_page(page.url)
        pages_data.append(
            {
                "url": full_page.url,
                "title": full_page.title,
                "body": getattr(full_page, "body", "") or "",
            }
        )
    print(f"  ✓ {len(pages_data)} Pages fetched")

    # --- Files Inventory ---
    files_data = []
    print("  ⏳ Fetching Files...")
    for file_obj in course.get_files():
        files_data.append(
            {
                "id": file_obj.id,
                "display_name": file_obj.display_name,
                "url": file_obj.url,
                "folder_id": file_obj.folder_id,
            }
        )
    print(f"  ✓ {len(files_data)} Files fetched")

    # --- Quizzes Inventory ---
    quizzes_data = []
    print("  ⏳ Fetching Quizzes...")
    for quiz in course.get_quizzes():
        quizzes_data.append(
            {
                "id": quiz.id,
                "title": quiz.title,
                "description": getattr(quiz, "description", "") or "",
                "html_url": getattr(quiz, "html_url", None),
            }
        )
    print(f"  ✓ {len(quizzes_data)} Quizzes fetched")

    # --- Discussions Inventory ---
    discussions_data = []
    print("  ⏳ Fetching Discussions...")
    for topic in course.get_discussion_topics():
        discussions_data.append(
            {
                "id": topic.id,
                "title": topic.title,
                "message": getattr(topic, "message", "") or "",
            }
        )
    print(f"  ✓ {len(discussions_data)} Discussions fetched")

    # ============================================================
    # 5. WRITE TO export.json
    # ============================================================
    export_payload = {
        "course_id": COURSE_ID,
        "course_name": course.name,
        "front_page": front_page_data,
        "modules": modules_data,
        "pages": pages_data,
        "files": files_data,
        "quizzes": quizzes_data,
        "discussions": discussions_data,
    }

    output_filename = "export.json"
    with open(output_filename, "w", encoding="utf-8") as f:
        json.dump(export_payload, f, indent=2)

    print(f"\n🎉 Export completed successfully! Saved snapshot to `{output_filename}`.")

    if IS_LIVE:
        print("💡 Live mode enabled: Subsequent scripts will execute API calls.")
    else:
        print("💡 Dry run complete: Review `export.json` before running audit/clean-up tasks.")

except Exception as e:
    print(f"\n❌ Error during execution: {e}")
    raise