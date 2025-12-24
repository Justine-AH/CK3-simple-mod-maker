from typing import Any
import re

class EventParser:
    
    def _parse_event_sections(self, event_text: str) -> dict[str, Any]:
        lines = event_text.splitlines()
        if not lines:
            return {}

        # 1) Detect header and event id
        event_header_pattern = re.compile(r"^\s*([A-Za-z0-9_]+\.[0-9]+)\s*=\s*\{")
        m = event_header_pattern.match(lines[0])
        if not m:
            raise ValueError("Not a valid event header: " + lines[0])
        event_id = m.group(1)

        depth = 0

        event_blocks: dict[str, Any] = {}
        event_blocks["id"] = event_id
        event_blocks["namespace"] = event_id.split(".")[0]

        i = 0
        n = len(lines)

        option_counter = 0

        while i < n:
            line = lines[i].split("#")[0]
            stripped = line.strip()

            # compute depth for this line: we treat contents at current depth,
            # then update for next line
            current_depth = depth
            # ---------------- depth-1 stuff (inside event root) ----------------
            if current_depth == 1:

                pattern = re.compile(r"^([A-Za-z0-9_.]+)\s*=")
                match = pattern.match(stripped)

                if match:
                    key = match.group(1)
                    if key == "option" or key == "override_background":
                        option_counter += 1
                        key = f"{key}_{option_counter}"

                    if "{" in stripped:
                        block_lines, new_i = self._collect_block(lines, i)
                        event_blocks[key] = "\n".join(block_lines)
                        i = new_i
                        depth += stripped.count("{")
                        depth -= stripped.count("}")
                        continue
                    else:
                        parts = stripped.split("=", 1)
                        if len(parts) == 2:
                            event_blocks[key] = parts[1].strip()
                        else:
                            event_blocks[key] = None
                        i += 1
                        continue

            # ---------------- update depth for the next iteration ----------------
            depth += line.count("{")
            depth -= line.count("}")

            i += 1

            if depth == 0:
                break

        return event_blocks

    def _collect_block(self, lines: list[str], start_idx: int):
        block_lines = []
        depth = 0
        i = start_idx

        while i < len(lines):
            # removes comments
            # ? would cause an issue for # inside string literals but who would be that crazy?
            line = lines[i].split("#")[0].strip()

            # remove the first opening brace and the header
            if i == start_idx:
                line = line.split("{", 1)[1]
                depth += 1
            if line is not None:
                block_lines.append(line)
            depth += line.count("{")
            depth -= line.count("}")
            if depth == 0:
                if i == start_idx:
                    i += 1
                break
            i += 1

        # remove last character of the last line
        # which should logically be a closing brace
        # considering commewnts are removed right...?
        block_lines[-1] = block_lines[-1][:-1]

        return block_lines, i
