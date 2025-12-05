import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import re
from typing import Any

TEMPLATE_PATH = Path(__file__).resolve().parent / "ck3templates" / "_events.info"

class CK3EventApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("CK3 Event Tools")
        self.root.geometry("1080x640")
        self.root.minsize(640, 240)
        
        self.events_dir_var = tk.StringVar(value="")
        self.event_info_file_label_var = tk.StringVar(value="(None)")
        self.event_files: dict[str, dict[str, dict[str, Any]]] = {}
        
        self.tree: ttk.Treeview | None = None
        self.block_container: tk.Canvas | None = None
        self.inner_frame: ttk.Frame | None = None
        
        self._build_gui()
        self._build_menu()
        
        # debug stuff
        # self.load_event_folder(initial_dir="./events")
        # self.render_event_blocks("pregnancy_events.txt", "pregnancy.0001")
        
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
        
        for item in self.tree.get_children():
            self.tree.delete(item)

        if self.event_files is None:
            return

        for filename in self.event_files:
            parent_id = self.tree.insert("", "end", text=filename, open=False)
            for event_id, event_block in self.event_files[filename].items():
                self.tree.insert(parent_id, "end", text=event_id, values=("event", event_block["id"], filename))

    def _parse_event_sections(self, event_text: str):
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
                # TODO: Make it dynamic?
                # Consider title and desc blocks
                if stripped.startswith("title") and "{" in stripped:
                    block_lines, new_i = self._collect_block(lines, i)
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
                    block_lines, new_i = self._collect_block(lines, i)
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
                    block_lines, new_i = self._collect_block(lines, i)
                    trigger_block = "\n".join(block_lines)
                    i = new_i
                    # update depth based on last processed line
                    depth += 1
                    continue

                if stripped.startswith("immediate") and "{" in stripped:
                    block_lines, new_i = self._collect_block(lines, i)
                    immediate_block = "\n".join(block_lines)
                    i = new_i
                    depth += 1
                    continue

                if stripped.startswith("option") and "{" in stripped:
                    block_lines, new_i = self._collect_block(lines, i)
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

    def _collect_block(self, lines: list[str], start_idx: int):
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

    def on_tree_select(self, event):
        if self.tree is None:
            return
        
        selected_items = self.tree.selection()
        if not selected_items:
            return
        
        item_id = selected_items[0]
        values = self.tree.item(item_id, "values") # event block
        
        if values[0] != "event":
            self._destroy_inner_frame()
            return

        filename: str = values[1]
        event_id: str = values[2]

        self.event_info_file_label_var.set(f"{filename} - {event_id}")

        self.render_event_blocks(filename, event_id)
        
    def render_event_blocks(self, filename: str, event_id: str):
        self._destroy_inner_frame()

        # Render each block dynamically
        for key, text in self.event_files[filename][event_id].items():
            if text is None or text == []:
                continue
            
            frame = ttk.LabelFrame(self.inner_frame, text=key.capitalize())
            frame.pack(fill="both", expand=False)

            if key == "options":
                for i, option in enumerate(text):
                    frame = ttk.LabelFrame(frame, text=f"Option #{i+1}")
                    frame.pack(fill="both", expand=False)
                    tree = ttk.Treeview(frame, show="tree", height=len(str(option).splitlines()))
                    tree.pack(fill="x", expand=False)
                    for line in str(option).splitlines():
                        tree.insert("", "end", text=line)
            else:
                tree = ttk.Treeview(frame, show="tree", height=len(str(text).splitlines()))
                tree.pack(fill="x", expand=False)
                for line in str(text).splitlines():
                    tree.insert("", "end", text=line)
                        

                
    def _destroy_inner_frame(self):
        if self.inner_frame is not None:
            for child in self.inner_frame.winfo_children():
                child.destroy()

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
        
        # ROW 3
        ttk.Label(
            main_content, 
            text="Event Block:"
        ).grid(row=3, column=0, sticky="w")

        # ROW 4
        self.block_container = tk.Canvas(
            main_content,
            background="white",
            borderwidth=1,
            highlightthickness=0
        )
        self.block_container.grid(row=4, column=0, sticky="nsew")

        main_content.rowconfigure(4, weight=1)

        scrollbar = ttk.Scrollbar(main_content, orient="vertical", command=self.block_container.yview)
        scrollbar.grid(row=4, column=1, sticky="ns")
        self.block_container.configure(yscrollcommand=scrollbar.set)
        
        self.inner_frame = ttk.Frame(self.block_container)
        self.block_window_id = self.block_container.create_window(
            (0, 0), window=self.inner_frame, anchor="nw"
        )
        
        def on_inner_config(event):
            if self.block_container is not None:
                self.block_container.configure(scrollregion=self.block_container.bbox("all"))
        self.inner_frame.bind("<Configure>", on_inner_config)

        def on_canvas_config(event):
            if self.block_container is not None:
                self.block_container.itemconfigure(self.block_window_id, width=event.width)
        self.block_container.bind("<Configure>", on_canvas_config)

        
        # ROW 5
        btn_frame = ttk.Frame(main_content)
        btn_frame.grid(row=5, column=0, sticky="e", pady=5)

        ttk.Button(btn_frame, text="New Event").grid(row=0, column=0, padx=(0, 5))
        ttk.Button(btn_frame, text="Save Changes").grid(row=0, column=1)

        main_pane.add(sidebar, minsize=100)
        main_pane.add(main_content, minsize=100)

        self.tree.bind("<<TreeviewSelect>>", self.on_tree_select)
        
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