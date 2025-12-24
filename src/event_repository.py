import tkinter as tk
from pathlib import Path
from typing import Any, TypeAlias
from event_parser import EventParser
from formatter import replace_lines
import re

type EventBlocks = dict[str, Any]
type Events = dict[str, EventBlocks]
type EventFolder = dict[str, Events]

# TODO: Write result response, msg box
# TODO: Atomic writes, tmp file?
# TODO: catch errors

class EventRepository:
    def __init__(self, parser):
        self.parser: EventParser = parser
    
    def load_event_files(self, folder: str) -> EventFolder:
        result: EventFolder = {}
        folder_path = Path(folder)
        pattern = re.compile(r"^\s*([A-Za-z0-9_]+\.[0-9]+)\s*=\s*\{")

        for file in folder_path.glob("*.txt"):
            events: Events = {}
            try:
                text = file.read_text(encoding="utf-8")
            except Exception:
                continue

            lines = text.splitlines()

            match_indices = []
            for i, line in enumerate(lines):
                m = pattern.match(line)
                if m:
                    match_indices.append(i)

            for i, start in enumerate(match_indices):
                end = match_indices[i + 1] if i + 1 < len(match_indices) else len(lines)
                block = "\n".join(lines[start:end])
                parsed: EventBlocks = self.parser._parse_event_sections(block)
                events[parsed["id"]] = parsed

            if events:
                result[file.name] = events

        return result

    def change_event_block(self, event_id: str, block: str, textbox: tk.Text, folder_name: str):
        new_lines = textbox.get("1.0", "end-1c")

        namespace = event_id.split(".")[0]
        filepath = self.get_filepath_by_namespace(namespace, folder_name)

        if filepath is None:
            return

        option_index = 0
        if block.startswith("option") or block.startswith("override_background"):
            option_index = int(block.rsplit("_", 1)[1])
            block = block.rsplit("_", 1)[0]

        event_pattern = re.compile(rf"^\s*{re.escape(event_id)}\s*=\s*\{{")
        block_pattern = re.compile(rf"^\s*{re.escape(block)}\s*=\s*")
        text = filepath.read_text(encoding="utf-8")
        lines = text.splitlines()

        event_found = False

        start_index = None
        end_index = 0

        for i, line in enumerate(lines):
            block_match = block_pattern.match(line)
            
            if not event_found:
                if event_pattern.match(line):
                    event_found = True
                continue
            
            if not block_match:
                continue
            
            if block == "option" or block == "override_background":
                if option_index != 1:
                    option_index -= 1
                    continue
            
            start_index = i
            if line.count("{") > line.count("}"):
                _, end_index = self.parser._collect_block(lines, i)
            break

        if start_index is None:
            return

        block_bool = "=" in new_lines
        if block_bool:
            new_lines = f"{block} = {{{new_lines.strip()}}}"
        else:
            new_lines = f"{block} = {new_lines.strip()}"

        new_text = replace_lines(text, start_index, end_index, new_lines)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(new_text)
        
    def change_event_id(self, event_id: list[str], new_id: str, folder_name: str):

        filepath = self.get_filepath_by_namespace(event_id[0], folder_name)
        old_event_id = f"{event_id[0]}.{event_id[1]}"

        if filepath is None:
            return

        text = filepath.read_text(encoding="utf-8")

        # this only account for event header and not references
        pattern = rf"\b{re.escape(old_event_id)}\s*=\s*\{{"
        replacement = f"{new_id} = {{"
        new_text, count = re.subn(pattern, replacement, text, count=1)
        # TODO: Account for all event references? not just in file?

        if count == 0:
            raise ValueError(f"Event ID {old_event_id} not found")

        filepath.write_text(new_text, encoding="utf-8")

        self.current_event_id = new_id
        
    def get_filepath_by_namespace(self, namespace: str, folder_name: str) -> Path | None:
        folder_path = Path(folder_name)

        for file in folder_path.glob("*.txt"):
            try:
                text = file.read_text(encoding="utf-8")
            except Exception:
                continue

            lines = text.splitlines()

            for line in lines:
                if line.strip().startswith("namespace"):
                    parts = line.split("=", 1)
                    if len(parts) == 2:
                        ns = parts[1].strip()
                        if ns == namespace.strip():
                            return file
        return None
