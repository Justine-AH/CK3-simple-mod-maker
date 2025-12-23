import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import re
from typing import Any
from dialogs import modify_event_id_dialog
import os

DEV_FEATURES = os.getenv("DEV_FEATURES", "").lower() == "true"
TEMPLATE_PATH = Path(__file__).resolve().parent / "ck3templates" / "_events.info"

def replace_lines(text: str, start_line: int, end_line: int, new_block: str):
    lines = text.splitlines()
    
    if end_line == 0:
        end_line = start_line
    
    end_line += 1 #important so we target the lines properly
    lines[start_line:end_line] = format_lines(new_block).splitlines()
    
    return "\n".join(lines)

def format_lines(text: str):
    new_string = text.replace("{", "{\n").replace("}", "\n}")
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

class CK3EventApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("CK3 Event Tools")
        self.root.geometry("1080x640")
        self.root.minsize(640, 240)
        
        self.events_dir_var = tk.StringVar(value="")
        self.event_info_file_label_var = tk.StringVar(value="(None)")
        self.event_files: dict[str, dict[str, dict[str, Any]]] = {}
        
        self.current_event_file: str | None = None
        self.current_event_id: str | None = None
        
        self.current_tab: str | None = None
        
        self.tree: ttk.Treeview | None = None
        self.notebook: ttk.Notebook | None = None
        
        self.button_change_id: ttk.Button | None = None
        
        self._build_gui()
        self._build_menu()
        
        # debug stuff
        if DEV_FEATURES:
            self.load_event_folder(initial_dir="./events")
            self.render_event_blocks("birth_events.txt", "birth.0002")
            self.event_info_file_label_var.set("birth_events.txt - birth.0002")
            self.current_event_file = "birth_events.txt"
            self.current_event_id = "birth.0002"
        
    def run(self):
        self.root.mainloop()
        
    def load_event_template(self) -> str:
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

    def select_event_folder(self) -> str:
        return filedialog.askdirectory(
            title="Select Event Folder",
            initialdir="./"
        )

    def load_event_files(self, folder: str) -> dict[str, dict[str, dict]]:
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
                parsed: dict = self._parse_event_sections(block)
                event_ids[parsed["id"]] = parsed

            if event_ids:
                result[file.name] = event_ids

        return result

    def load_event_folder(self, initial_dir: str = ""):
        template = self.load_event_template()
        if template:
            print("TEMPLATE LOADED")
        else:
            return
        
        if initial_dir is not None and initial_dir != "":
            event_path = initial_dir
        else:
            event_path = self.select_event_folder()
            
        if event_path:
            print("EVENT PATH SELECTED")
        else:
            return
        
        self.events_dir_var.set(event_path)
        self.event_files = self.load_event_files(self.events_dir_var.get())

        print(f"Loaded {len(self.event_files)} event files:", ", ".join(self.event_files))
        
        if self.tree is None:
            return

        for item in self.tree.get_children():
            self.tree.delete(item)

        for filename in self.event_files:
            parent_id = self.tree.insert("", "end", text=filename, values=("file", filename), open=False)
            for event_id, event_block in self.event_files[filename].items():
                self.tree.insert(parent_id, "end", text=event_id, values=("event", filename, event_block["id"]))

    def refresh_events(self):
        self.event_files = self.load_event_files(self.events_dir_var.get())
        
        if self.tree is None:
            return
        
        expanded: set[str] = set()
        for item in self.tree.get_children(""):
            expanded |= self._collect_expanded_items(item)
            
        selected = None
        sel = self.tree.selection()
        if sel:
            selected = self.tree.item(sel[0], "text")
        
        for item in self.tree.get_children():
            self.tree.delete(item)

        if self.event_files is None:
            return

        for filename in self.event_files:
            parent_id = self.tree.insert("", "end", text=filename, values=("file", filename), open=False)
            for event_id, event_block in self.event_files[filename].items():
                self.tree.insert(parent_id, "end", text=event_id, values=("event", filename, event_block["id"]))

        for iid in self.tree.get_children(""):
            self._restore_expanded_items(iid, expanded)

        if selected:
            self._restore_selected_item(selected)
    
    def restore_tab_selection(self):
        if self.notebook is None:
            return
        
        if self.current_tab is not None:
            self.notebook.select(self.current_tab)
            
    def _collect_expanded_items(self, item) -> set[str]:
        if self.tree is None:
            return set()
        
        expanded: set[str] = set()
        if self.tree.item(item, "open"):
            expanded.add(self.tree.item(item, "text"))

        for child in self.tree.get_children(item):
            expanded |= self._collect_expanded_items(child)

        return expanded
    
    def _restore_expanded_items(self, item, expanded_set):
        if self.tree is None:
            return
        text = self.tree.item(item, "text")
        if text in expanded_set:
            self.tree.item(item, open=True)

        for child in self.tree.get_children(item):
            self._restore_expanded_items(child, expanded_set)
            
    def _restore_selected_item(self, target_text):
        if self.tree is None:
            return
        for item in self.tree.get_children(""):
            if self._try_select_item(item, target_text):
                return

    def _try_select_item(self, item, target_text):
        if self.tree is None:
            return
        if self.tree.item(item, "text") == target_text:
            self.tree.selection_set(item)
            self.tree.see(item)
            return True

        for child in self.tree.get_children(item):
            if self._try_select_item(child, target_text):
                return True

        return False
        
    def _parse_event_sections(self, event_text: str):
        lines = event_text.splitlines()
        if not lines:
            return {}

        # 1) Detect header and event id
        event_header_pattern = re.compile(r'^\s*([A-Za-z0-9_]+\.[0-9]+)\s*=\s*\{')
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
                    if key == "option":
                        option_counter += 1
                        key = f"option_{option_counter}"
                    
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

    def on_tree_select(self, event):
        if self.tree is None:
            return
        
        selected_items = self.tree.selection()
        if not selected_items:
            return
        
        item_id = selected_items[0]
        values = self.tree.item(item_id, "values") # event block
        
        if values[0] != "event":
            self._clear_notebook_tabs()
            return

        filename: str = values[1]
        event_id: str = values[2]

        self.current_event_file = filename
        self.current_event_id = event_id

        self.render_event_blocks(filename, event_id)
        self.event_info_file_label_var.set(f"{filename} - {event_id}")
    
    def on_tab_changed(self, event):
        if self.notebook is None:
            return
        
        self.current_tab = self.notebook.index("current")
        
    def render_event_blocks(self, filename: str, event_id: str):
        self._clear_notebook_tabs()
        if self.notebook is None:
            return

        for key, text in self.event_files[filename][event_id].items():
            if text is None or text == []:
                continue
            
            if key == "id":
                if self.button_change_id is not None:
                    self.button_change_id.state(["!disabled"])
                continue
            
            if key == "namespace":
                continue
            
            frame = ttk.Frame(self.notebook)
            frame.pack(fill="both", expand=False)
            
            self.notebook.add(frame, text=key.capitalize())
            
            btn_frame = ttk.Frame(frame)
            btn_frame.pack(side="bottom", fill="both", expand=True)
            
            scrollbar = ttk.Scrollbar(frame)
            scrollbar.pack(side="right", fill="y")

            textbox = tk.Text(
                frame,
                wrap="none",
                undo=True,
                font=("Consolas", 11)
            )
            textbox.pack(fill="both", expand=True)

            textbox.insert("1.0", format_lines(text))
                
            textbox.config(yscrollcommand=scrollbar.set)
            scrollbar.config(command=textbox.yview)
            
            ttk.Button(
                btn_frame, 
                text=f"Save Changes", 
                command=lambda k=key, t=textbox: self.change_event_block(event_id, k, t)
            ).pack(side="right")

    def change_event_block(self, event_id: str, block: str, textbox: tk.Text):
        new_lines = textbox.get("1.0", "end-1c")
        
        namespace = event_id.split('.')[0]
        filepath = self.get_filepath_by_namespace(namespace)
        
        if filepath is None:
            return
        if filepath.name not in self.event_files:
            return
        if event_id not in self.event_files[filepath.name]:
            return
        
        option_index = 0
        if block.startswith('option'):
            option_index = int(block.split('_')[1])
            block = block.split('_')[0]
            
        event_pattern = re.compile(rf'^\s*{re.escape(event_id)}\s*=\s*\{{')
        block_pattern = re.compile(rf'^\s*{re.escape(block)}\s*=\s*')
        text = filepath.read_text(encoding="utf-8")
        lines = text.splitlines()
        
        event_found = False
        block_found = False
        
        start_index, end_index = 0, 0
        
        for i, line in enumerate(lines):
            event_match = event_pattern.match(line)
            block_match = block_pattern.match(line)
            if event_match:
                event_found = True
            if event_found:
                if block_match:
                    if block == "option":
                        if option_index == 1:
                            block_found = True
                        else:
                            option_index -= 1
                            continue
                    block_found = True
            if block_found:
                start_index = i
                if "{" in line:
                    _, end_index = self._collect_block(lines, i)
                    break
                else:
                    break
        
        if start_index == 0:
            return
        
        block_bool = "=" in new_lines
        if block_bool:
            new_lines = f"{block} = {{{new_lines}}}"
        else:
            new_lines = f"{block} = {new_lines}"
        
        new_text = replace_lines(text, start_index, end_index, new_lines)
        
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(new_text)
        
        self.refresh_all()
    
    def refresh_all(self):
        self.refresh_events()
        if self.current_event_file is not None and self.current_event_id is not None:
            self.render_event_blocks(self.current_event_file, self.current_event_id)
        self.restore_tab_selection()
        
    def _clear_notebook_tabs(self) -> None:
        if self.notebook is None:
            return
        for tab_id in self.notebook.tabs():
            self.notebook.forget(tab_id)
            
        if self.button_change_id is not None:
            self.button_change_id.state(["disabled"])
            
        self.event_info_file_label_var.set(f"(None)")

    def on_button_change_id(self):
        # TODO: validation does not include checking for duplicates yet
        # but maybe should allow that with a visual warning?
        if self.current_event_id is None:
            return
        
        event_id = self.current_event_id.split(".")
        new_id = modify_event_id_dialog(self.root, event_id[0], event_id[1])
        
        if new_id is None or new_id == event_id[1]:
            return
        
        new_event_id = f"{event_id[0]}.{new_id}"
        self.change_event_id(event_id, new_event_id)

    def change_event_id(self, event_id: list[str], new_id: str):
        self.refresh_events()
        
        filepath = self.get_filepath_by_namespace(event_id[0])
        old_event_id = f"{event_id[0]}.{event_id[1]}"
        
        if filepath is None:
            return
        if filepath.name not in self.event_files:
            return
        if old_event_id not in self.event_files[filepath.name]:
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
        
        self.refresh_all()
        self.event_info_file_label_var.set(f"{filepath} - {new_id}")
        self.current_event_id = new_id
        
    def get_filepath_by_namespace(self, namespace: str) -> Path | None:
        folder_path = Path(self.events_dir_var.get())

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
    
    def _build_gui(self):
        main_pane = tk.PanedWindow(
            self.root, 
            orient="horizontal", 
            sashwidth=2, 
            sashrelief="flat", 
            bg="#d0d0d0"
        )
        main_pane.pack(fill="both", expand=True)
        
        # Sidebar for event file list
        sidebar = ttk.Frame(main_pane, padding=(8, 8, 6, 8))
        sidebar.columnconfigure(0, weight=1)
        sidebar.rowconfigure(1, weight=1)
        
        self.tree = ttk.Treeview(sidebar, height=12)
        self.tree.heading("#0", text="Event Files / Events")  # column 0
        self.tree.grid(row=1, column=0, sticky="nsew", pady=(4, 0))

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

        ttk.Label(
            event_info, 
            textvariable = self.event_info_file_label_var
        ).grid(row=0, column=1, sticky="w")
        
        self.button_change_id = ttk.Button(event_info, text="Change Event ID", command=self.on_button_change_id)
        self.button_change_id.grid(row=0, column=3, padx=(0, 5))
        
        if self.button_change_id is not None:
            self.button_change_id.state(["disabled"])

        # ROW 4
        self.notebook = ttk.Notebook(main_content)
        self.notebook.grid(row=4, column=0, sticky="nsew")
        
        main_content.rowconfigure(4, weight=1)
        
        # ROW 5
        btn_frame = ttk.Frame(main_content)
        btn_frame.grid(row=5, column=0, sticky="e", pady=5)

        main_pane.add(sidebar, minsize=100)
        main_pane.add(main_content, minsize=100)

        self.tree.bind("<<TreeviewSelect>>", self.on_tree_select)
        self.notebook.bind("<<NotebookTabChanged>>", self.on_tab_changed)
        
    def _build_menu(self):
        menubar = tk.Menu(self.root)
        file_menu = tk.Menu(menubar, tearoff=0)

        file_menu.add_command(label="Load Events", command=self.load_event_folder)
        file_menu.add_command(label="Refresh", command=self.refresh_events)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.destroy)

        menubar.add_cascade(label="File", menu=file_menu)
        self.root.config(menu=menubar)


def main():
    app = CK3EventApp()
    app.run()

if __name__ == "__main__":
    main()