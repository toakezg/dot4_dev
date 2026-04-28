from pathlib import Path
from datetime import datetime
import json
import shutil
import sys

ROOT = Path("E:/")
EVENTS_RELATIVE_PATH = Path(".4/inbox/events")

sys.path.append("E:/XP4Life")
from xp4l_consumer import process_event


def find_event_dirs(root: Path):
    return list(root.rglob(str(EVENTS_RELATIVE_PATH)))


def load_event(event_file: Path):
    with event_file.open("r", encoding="utf-8") as f:
        return json.load(f)


def move_event(event_file: Path, target_folder_name: str):
    inbox_dir = event_file.parent.parent
    target_dir = inbox_dir / target_folder_name
    target_dir.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target_file = target_dir / f"{event_file.stem}_{stamp}{event_file.suffix}"

    shutil.move(str(event_file), str(target_file))
    return target_file


def deliver_to_xp4l(event: dict):
    result = process_event(event)
    print("XP4L:", result, "-", event.get("id"))
    return result


def main():
    print("DOT4 COURIER START")
    print("Scanning:", ROOT)

    event_dirs = find_event_dirs(ROOT)
    print("Event dirs found:", len(event_dirs))

    total_seen = 0
    total_success = 0
    total_skip = 0
    total_fail = 0
    total_error = 0

    for events_dir in event_dirs:
        json_files = list(events_dir.glob("*.json"))

        if json_files:
            print("\nDIR:", events_dir)
            print("JSON files:", len(json_files))

        for event_file in json_files:
            total_seen += 1

            try:
                event = load_event(event_file)
                result = deliver_to_xp4l(event)

                if result == "SUCCESS":
                    moved_to = move_event(event_file, "processed")
                    total_success += 1
                    print("PROCESSED:", moved_to)

                elif result == "SKIP":
                    moved_to = move_event(event_file, "processed")
                    total_skip += 1
                    print("DUPLICATE/SKIPPED:", moved_to)

                else:
                    moved_to = move_event(event_file, "failed")
                    total_fail += 1
                    print("FAILED:", moved_to)

            except Exception as e:
                total_error += 1
                print("ERROR:", event_file, e)

                try:
                    moved_to = move_event(event_file, "failed")
                    print("FAILED:", moved_to)
                except Exception as move_error:
                    print("FAILED TO MOVE ERROR FILE:", event_file, move_error)

    print("\nDOT4 COURIER SUMMARY")
    print("Seen:", total_seen)
    print("Success:", total_success)
    print("Skipped duplicates:", total_skip)
    print("Failed validation:", total_fail)
    print("Errored JSON/load:", total_error)
    print("Done.")


if __name__ == "__main__":
    main()