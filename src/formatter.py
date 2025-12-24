
def replace_lines(text: str, start_line: int, end_line: int, new_block: str):
    lines = text.splitlines()

    if end_line == 0:
        end_line = start_line

    end_line += 1  # important so we target the lines properly
    lines[start_line:end_line] = format_lines(new_block).splitlines()

    return "\n".join(lines)

def format_lines(text: str):
    new_string = text.split("#")[0].replace("{", "{\n").replace("}", "\n}")
    level = 1
    out = []

    for line in new_string.splitlines():
        line = line.strip()

        if not line:
            continue

        level -= line.count("}")
        out.append(" " * (4 * level) + line)
        level += line.count("{")

    return "\n".join(out)
