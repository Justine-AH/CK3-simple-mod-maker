import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import re
import pprint

# TODO: Maybe turn into a class...

TEMPLATE_PATH = Path(__file__).resolve().parent / "ck3templates" / "_events.info"

def load_event_template() -> str:
    try:
        return TEMPLATE_PATH.read_text(encoding="utf-8")
    except FileNotFoundError:
        messagebox.showerror(
            "Template not found",
            f"Could not find template file:\n{TEMPLATE_PATH}"
        )
    except Exception as e:
        messagebox.showerror("Error", f"Error reading template file:\n{e}")
    return ""

def select_event_folder() -> str:
    return filedialog.askdirectory(
        title="Select Event Folder",
        initialdir="./"
    )

def load_event_files(folder: str) -> dict[str, dict[str, dict]]:
    result: dict[str, dict[str, dict]] = {}
    folder_path = Path(folder)
    pattern = re.compile(r'^\s*([A-Za-z0-9_]+\.[0-9]+)\s*=\s*\{')

    for file in folder_path.glob("*.txt"):
        event_ids = {}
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
            parsed: dict = parse_event_sections(block)
            event_ids[parsed["id"]] = parsed

        if event_ids:
            result[file.name] = event_ids

    return result

def load_event_folder(tree: ttk.Treeview, events_dir_var: tk.StringVar):
    template = load_event_template()
    if template:
        print("TEMPLATE LOADED")
    else:
        return
    
    event_path = "./events"
    # event_path = select_event_folder()
    if event_path:
        print("EVENT PATH SELECTED")
    else:
        return
    
    events_dir_var.set(event_path)
    event_files = load_event_files(events_dir_var.get())

    print(f"Loaded {len(event_files)} event files:", ", ".join(event_files))

    for item in tree.get_children():
        tree.delete(item)

    for filename in event_files:
        parent_id = tree.insert("", "end", text=filename, open=False)
        for event_id, event_block in event_files[filename].items():
            print(type(event_block))
            tree.insert(parent_id, "end", text=event_id, values=("event", event_block, filename))

def refresh_tree(tree: ttk.Treeview, events_dir_var: tk.StringVar):
    event_files = load_event_files(events_dir_var.get())
    for item in tree.get_children():
        tree.delete(item)

    if event_files is None:
        return

    for filename in event_files:
        parent_id = tree.insert("", "end", text=filename, open=False)
        for event_id, event_block in event_files[filename].items():
            tree.insert(parent_id, "end", text=event_id, values=("event", event_block, filename))

def parse_event_sections(event_text: str):
    lines = event_text.splitlines()
    if not lines:
        return {}

    # 1) Detect header and event id
    pattern = re.compile(r'^\s*([A-Za-z0-9_]+\.[0-9]+)\s*=\s*\{')
    m = pattern.match(lines[0])
    if not m:
        raise ValueError("Not a valid event header: " + lines[0])
    event_id = m.group(1)

    depth = 0
    trigger_block = None
    immediate_block = None
    options = []
    title = None
    desc = None

    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        # compute depth for this line: we treat contents at current depth,
        # then update for next line
        current_depth = depth

        # ---------------- depth-1 stuff (inside event root) ----------------
        if current_depth == 1:
            # Consider title and desc blocks
            if stripped.startswith("title") and "{" in stripped:
                block_lines, new_i = _collect_block(lines, i)
                title = "\n".join(block_lines)
                i = new_i
                # update depth based on last processed line
                depth += 1
                continue
            elif stripped.startswith("title"):
                parts = stripped.split("=", 1)
                if len(parts) == 2:
                    title = parts[1].strip()
            if stripped.startswith("desc") and "{" in stripped:
                block_lines, new_i = _collect_block(lines, i)
                desc = "\n".join(block_lines)
                i = new_i
                # update depth based on last processed line
                depth += 1
                continue
            elif stripped.startswith("desc"):
                parts = stripped.split("=", 1)
                if len(parts) == 2:
                    desc = parts[1].strip()

            # Block starts: trigger, immediate, option
            if stripped.startswith("trigger") and "{" in stripped:
                block_lines, new_i = _collect_block(lines, i)
                trigger_block = "\n".join(block_lines)
                i = new_i
                # update depth based on last processed line
                depth += 1
                continue

            if stripped.startswith("immediate") and "{" in stripped:
                block_lines, new_i = _collect_block(lines, i)
                immediate_block = "\n".join(block_lines)
                i = new_i
                depth += 1
                continue

            if stripped.startswith("option") and "{" in stripped:
                block_lines, new_i = _collect_block(lines, i)
                options.append("\n".join(block_lines))
                i = new_i
                depth += 1
                continue

        # ---------------- update depth for the next iteration ----------------
        depth += line.count("{")
        depth -= line.count("}")

        i += 1

        if depth == 0:
            break

    return {
        "id": event_id,
        "title": title,
        "desc": desc,
        "trigger": trigger_block,
        "immediate": immediate_block,
        "options": options,
    }

def _collect_block(lines: list[str], start_idx: int):
    block_lines = []
    depth = 0
    i = start_idx

    while i < len(lines):
        line = lines[i]
        block_lines.append(line)
        depth += line.count("{")
        depth -= line.count("}")
        if depth == 0 and i > start_idx:
            break
        i += 1

    return block_lines, i

def main():
    root = tk.Tk()
    root.title("CK3 Event Tools")

    root.geometry("1080x640")
    root.minsize(640, 240)

    main_pane = tk.PanedWindow(root, orient="horizontal", sashwidth=2, sashrelief="flat", bg="#d0d0d0")
    main_pane.pack(fill="both", expand=True)

    current_events_dir = tk.StringVar(value="")
    
    # Sidebar for event file list
    sidebar = ttk.Frame(main_pane, padding=(8, 8, 6, 8))
    sidebar.columnconfigure(0, weight=1)
    tree = ttk.Treeview(sidebar, height=12)
    tree.heading("#0", text="Event Files / Events")  # column 0
    tree.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
    sidebar.rowconfigure(1, weight=1)

    main_content = ttk.Frame(main_pane, padding=12)
    main_content.columnconfigure(0, weight=1)

    # ROW 0
    ttk.Label(
        main_content, 
        text="CK3 Event Template Helper", 
        font=("Segoe UI", 14, "bold")
    ).grid(row=0, column=0, sticky="w")

    # ROW 1
    ttk.Label(
        main_content, 
        text="Use File → Load Events to choose a folder and list its .txt files."
    ).grid(row=1, column=0, sticky="w", pady=(8, 0))

    # ROW 2
    event_info = ttk.Frame(main_content)
    event_info.columnconfigure(1, weight=1)
    event_info.grid(row=2, column=0, sticky="ew", pady=(8, 4))

    ttk.Label(
        event_info, 
        text="File:"
    ).grid(row=0, column=0, sticky="w", pady=(8, 4))

    event_info_file_label_var = tk.StringVar(value="(None)")
    ttk.Label(
        event_info, 
        textvariable=event_info_file_label_var
    ).grid(row=0, column=1, sticky="w")
    
    # ROW 3
    ttk.Label(
        main_content, 
        text="Event Block:"
    ).grid(row=3, column=0, sticky="w")

    # ROW 4
    event_text = tk.Text(
        main_content, 
        height=20
    )
    event_text.grid(row=4, column=0, sticky="nsew")

    main_content.rowconfigure(4, weight=1)

    scrollbar = ttk.Scrollbar(main_content, orient="vertical", command=event_text.yview)
    scrollbar.grid(row=4, column=1, sticky="ns")
    event_text.configure(yscrollcommand=scrollbar.set)

    # ROW 5
    btn_frame = ttk.Frame(main_content)
    btn_frame.grid(row=5, column=0, sticky="e", pady=5)

    ttk.Button(btn_frame, text="New Event").grid(row=0, column=0, padx=(0, 5))
    ttk.Button(btn_frame, text="Save Changes").grid(row=0, column=1)

    main_pane.add(sidebar, minsize=100)
    main_pane.add(main_content, minsize=100)

    menubar = tk.Menu(root)
    file_menu = tk.Menu(menubar, tearoff=0)
    file_menu.add_command(label="Load Events", command=lambda: load_event_folder(tree, current_events_dir))
    file_menu.add_command(label="Refresh", command=lambda: refresh_tree(tree, current_events_dir))
    file_menu.add_separator()
    file_menu.add_command(label="Exit", command=root.destroy)
    menubar.add_cascade(label="File", menu=file_menu)
    root.config(menu=menubar)

    load_event_folder(tree, current_events_dir)
    
    def on_tree_select(event):
        selected_items = tree.selection()
        if not selected_items:
            return

        item_id = selected_items[0]

        values = tree.item(item_id, "values") # event block

        if not values:
            return

        kind = values[0]

        if kind == "event":
            # Child row: load event data
            event_block: dict = values[1]
            filename: str = values[2]

            event_info_file_label_var.set(filename)

            event_text.delete("1.0", "end")
            event_text.insert("1.0", event_block[0])

    tree.bind("<<TreeviewSelect>>", on_tree_select)

    root.mainloop()

if __name__ == "__main__":
    main()