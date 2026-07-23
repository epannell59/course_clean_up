"""
Canvas Course Dependency Audit Tool

This script:
1. Loads `export.json` created by `gather_course_content.py`.
2. Identifies all "Root Entry Points" (Home/Front Page & Active Modules).
3. Parses HTML body content (using regex) to recursively discover 
   internally linked Pages, Files, Quizzes, and Discussions.
4. Identifies orphan items (items present in the course but not linked anywhere).
5. Outputs `audit_report.json` for downstream cleanup scripts.
"""

import json
import os
import re

EXPORT_FILE = "export.json"
REPORT_FILE = "audit_report.json"

# ============================================================
# 1. LOAD EXPORT DATA
# ============================================================
if not os.path.exists(EXPORT_FILE):
    raise FileNotFoundError(
        f"Could not find `{EXPORT_FILE}`. Please run `gather_course_content.py` first."
    )

print(f"📖 Reading `{EXPORT_FILE}`...")
with open(EXPORT_FILE, "r", encoding="utf-8") as f:
    data = json.load(f)

course_id = data.get("course_id")
print(f"🔍 Auditing Course ID: {course_id} ({data.get('course_name')})")

# ============================================================
# 2. EXTRACT SEED / ROOT ENTRY POINTS
# ============================================================
active_page_urls = set()
active_file_ids = set()
active_quiz_ids = set()
active_discussion_ids = set()

# Process Front / Home Page
front_page = data.get("front_page")
if front_page and front_page.get("url"):
    active_page_urls.add(front_page["url"])

# Process Modules
modules = data.get("modules", [])
for mod in modules:
    for item in mod.get("items", []):
        item_type = item.get("type")
        content_id = item.get("content_id")
        page_url = item.get("page_url")

        if item_type == "Page" and page_url:
            active_page_urls.add(page_url)
        elif item_type == "File" and content_id:
            active_file_ids.add(int(content_id))
        elif item_type in ["Quiz", "Assignment"] and content_id:
            active_quiz_ids.add(int(content_id))
        elif item_type == "Discussion" and content_id:
            active_discussion_ids.add(int(content_id))

print(f"\n🌱 Root Entry Points Found:")
print(f"   - Pages in Modules/Home: {len(active_page_urls)}")
print(f"   - Files in Modules: {len(active_file_ids)}")
print(f"   - Quizzes in Modules: {len(active_quiz_ids)}")
print(f"   - Discussions in Modules: {len(active_discussion_ids)}")

# ============================================================
# 3. RECURSIVE HTML LINK EXTRACTION
# ============================================================
# Regex matching patterns for Canvas internal links:
# e.g., /courses/12345/pages/module-1-overview
# e.g., /courses/12345/files/67890/download
# e.g., /courses/12345/quizzes/54321
# e.g., /courses/12345/discussion_topics/98765

PAGE_REGEX = re.compile(r"/courses/\d+/pages/([a-zA-Z0-9\-_%]+)", re.IGNORECASE)
FILE_REGEX = re.compile(r"/courses/\d+/files/(\d+)", re.IGNORECASE)
QUIZ_REGEX = re.compile(r"/courses/\d+/quizzes/(\d+)", re.IGNORECASE)
DISC_REGEX = re.compile(r"/courses/\d+/discussion_topics/(\d+)", re.IGNORECASE)

# Quick lookup maps for HTML bodies
all_pages_map = {p["url"]: p.get("body", "") for p in data.get("pages", [])}
all_discussions_map = {d["id"]: d.get("message", "") for d in data.get("discussions", [])}
all_quizzes_map = {q["id"]: q.get("description", "") for q in data.get("quizzes", [])}

scanned_pages = set()
scanned_discussions = set()
scanned_quizzes = set()

def scan_html(html_text):
    """Parses raw HTML text and adds any embedded Canvas item links to active sets."""
    if not html_text:
        return

    # Extract linked Pages
    for match in PAGE_REGEX.findall(html_text):
        # Clean slug of query parameters if present
        clean_slug = match.split("?")[0].split("#")[0]
        active_page_urls.add(clean_slug)

    # Extract linked Files
    for match in FILE_REGEX.findall(html_text):
        active_file_ids.add(int(match))

    # Extract linked Quizzes
    for match in QUIZ_REGEX.findall(html_text):
        active_quiz_ids.add(int(match))

    # Extract linked Discussions
    for match in DISC_REGEX.findall(html_text):
        active_discussion_ids.add(int(match))

# Run Home Page HTML scan
if front_page and front_page.get("body"):
    scan_html(front_page["body"])

# Iteratively scan reachable HTML bodies until no new links are discovered
print("\n🔄 Running recursive link discovery across active content...")
while True:
    new_scans = 0

    # Scan active pages not yet processed
    pages_to_scan = active_page_urls - scanned_pages
    for p_url in list(pages_to_scan):
        scanned_pages.add(p_url)
        body = all_pages_map.get(p_url, "")
        if body:
            scan_html(body)
            new_scans += 1

    # Scan active discussions not yet processed
    discussions_to_scan = active_discussion_ids - scanned_discussions
    for d_id in list(discussions_to_scan):
        scanned_discussions.add(d_id)
        body = all_discussions_map.get(d_id, "")
        if body:
            scan_html(body)
            new_scans += 1

    # Scan active quizzes not yet processed
    quizzes_to_scan = active_quiz_ids - scanned_quizzes
    for q_id in list(quizzes_to_scan):
        scanned_quizzes.add(q_id)
        body = all_quizzes_map.get(q_id, "")
        if body:
            scan_html(body)
            new_scans += 1

    if new_scans == 0:
        break

print("✅ Link discovery complete!")

# ============================================================
# 4. IDENTIFY UNUSED / ORPHAN ITEMS
# ============================================================
# Unused Pages
unused_pages = [
    p for p in data.get("pages", [])
    if p["url"] not in active_page_urls
]

# Unused Files
unused_files = [
    f for f in data.get("files", [])
    if f["id"] not in active_file_ids
]

# Unused Quizzes
unused_quizzes = [
    q for q in data.get("quizzes", [])
    if q["id"] not in active_quiz_ids
]

# Unused Discussions
unused_discussions = [
    d for d in data.get("discussions", [])
    if d["id"] not in active_discussion_ids
]

# ============================================================
# 5. WRITE AUDIT REPORT
# ============================================================
report_payload = {
    "course_id": course_id,
    "summary": {
        "total_pages": len(data.get("pages", [])),
        "unused_pages_count": len(unused_pages),
        "total_files": len(data.get("files", [])),
        "unused_files_count": len(unused_files),
        "total_quizzes": len(data.get("quizzes", [])),
        "unused_quizzes_count": len(unused_quizzes),
        "total_discussions": len(data.get("discussions", [])),
        "unused_discussions_count": len(unused_discussions)
    },
    "unused_items": {
        "pages": unused_pages,
        "files": unused_files,
        "quizzes": unused_quizzes,
        "discussions": unused_discussions
    }
}

with open(REPORT_FILE, "w", encoding="utf-8") as f:
    json.dump(report_payload, f, indent=2)

print("\n==================================================")
print("📊 AUDIT RESULTS SUMMARY")
print("==================================================")
print(f"📄 Pages:       {len(unused_pages)} unused out of {len(data.get('pages', []))}")
print(f"📁 Files:       {len(unused_files)} unused out of {len(data.get('files', []))}")
print(f"📝 Quizzes:     {len(unused_quizzes)} unused out of {len(data.get('quizzes', []))}")
print(f"💬 Discussions: {len(unused_discussions)} unused out of {len(data.get('discussions', []))}")
print(f"\n🎉 Saved audit findings to `{REPORT_FILE}`.")