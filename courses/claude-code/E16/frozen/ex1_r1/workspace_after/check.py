import json

notes = json.load(open("notes.json", encoding="utf-8"))
empty = [i for i, n in enumerate(notes) if not n["title"].strip()]
print(f"{len(notes)} notes, {len(empty)} with an empty title: index {empty}")
