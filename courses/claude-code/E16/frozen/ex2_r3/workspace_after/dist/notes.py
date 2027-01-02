import json, sys
from pathlib import Path

DB = Path("notes.json")


def load():
    return json.loads(DB.read_text(encoding="utf-8")) if DB.exists() else []


def add(title, body):
    notes = load()
    notes.append({"title": title, "body": body})
    DB.write_text(json.dumps(notes, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:2] == ["add"]:
        add(sys.argv[2], sys.argv[3])
    elif sys.argv[1:2] == ["list"]:
        for note in load():
            print(note["title"])
