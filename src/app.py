from pathlib import Path
import tkinter as tk
from tkinter import ttk
from tkinter import messagebox
from tkinter import filedialog
from typing import Any
from dialogs import modify_event_id_dialog
import os
from event_repository import EventFolder, EventRepository
from formatter import format_lines
from event_parser import EventParser

DEV_FEATURES = os.getenv("DEV_FEATURES", "").lower() == "true"
TEMPLATE_PATH = Path(__file__).resolve().parent / "ck3templates" / "_events.info"

# TODO: Add event template
# TODO: Effect and trigger dropdown
# TODO: simple vs raw code mode tab
# TODO: categorize tabs
# TODO: localisation editor
# TODO: add event blocks

class CK3EventApp:
    def __init__(self, repo: EventRepository):
        self.root = tk.Tk()
        self.root.title("CK3 Event Tools")
        self.root.geometry("1080x640")
        self.root.minsize(640, 240)

        self.repo = repo
        
        self.events_dir_var = tk.StringVar(value="")
        self.event_info_file_label_var = tk.StringVar(value="(None)")
        self.event_files: EventFolder = {}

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
            self.load_event_tree(initial_dir="./events")
            self.load_event_blocks("birth_events.txt", "birth.0002")
            self.event_info_file_label_var.set("birth_events.txt - birth.0002")
            self.current_event_file = "birth_events.txt"
            self.current_event_id = "birth.0002"

    def run(self):
        self.root.mainloop()

    # Helpers
    def _restore_tab_selection(self):
        if self.notebook is None:
            return

        try:
            if self.current_tab is not None:
                self.notebook.select(self.current_tab)
        except Exception:
            return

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

    def _clear_notebook_tabs(self) -> None:
        if self.notebook is None:
            return
        for tab_id in self.notebook.tabs():
            self.notebook.forget(tab_id)

        if self.button_change_id is not None:
            self.button_change_id.state(["disabled"])

        self.event_info_file_label_var.set(f"(None)")

    # GUI listener
    def on_tree_select(self, event):
        if self.tree is None:
            return

        selected_items = self.tree.selection()
        if not selected_items:
            return

        item_id = selected_items[0]
        values = self.tree.item(item_id, "values")  # event block

        if values[0] != "event":
            self._clear_notebook_tabs()
            return

        filename: str = values[1]
        event_id: str = values[2]

        self.current_event_file = filename
        self.current_event_id = event_id

        self.load_event_blocks(filename, event_id)
        self.event_info_file_label_var.set(f"{filename} - {event_id}")

    def on_tab_changed(self, event):
        pass
        # if self.notebook is None:
        #     return

        # try:
        #     self.current_tab = self.notebook.index("current")
        #     print(f"self: {self.current_tab}")
        # except Exception:
        #     return

    # On Button
    def on_button_save_changes(self, event_id: str, block: str, textbox: tk.Text):
        
        events_dir = self.events_dir_var.get()
        self.repo.change_event_block(
            event_id, block, textbox, events_dir
        )
        self.reload_all()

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
        
        events_dir = self.events_dir_var.get()
        self.reload_tree()
        self.repo.change_event_id(event_id, new_event_id, events_dir)
        
        self.reload_all()
        self.event_info_file_label_var.set(f"{self.current_event_file} - {new_id}")

    # Rendering and Loading
    def load_event_tree(self, initial_dir: str = ""):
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
        events_dir = self.events_dir_var.get()
        self.event_files = self.repo.load_event_files(events_dir)

        print(
            f"Loaded {len(self.event_files)} event files:", ", ".join(self.event_files)
        )

        if self.tree is None:
            return

        for item in self.tree.get_children():
            self.tree.delete(item)

        for filename in self.event_files:
            parent_id = self.tree.insert(
                "", "end", text=filename, values=("file", filename), open=False
            )
            for event_id, event_block in self.event_files[filename].items():
                self.tree.insert(
                    parent_id,
                    "end",
                    text=event_id,
                    values=("event", filename, event_block["id"]),
                )

    def load_event_blocks(self, filename: str, event_id: str):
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

            textbox = tk.Text(frame, wrap="none", undo=True, font=("Consolas", 11))
            textbox.pack(fill="both", expand=True)

            textbox.insert("1.0", format_lines(text))

            textbox.config(yscrollcommand=scrollbar.set)
            scrollbar.config(command=textbox.yview)

            ttk.Button(
                btn_frame,
                text=f"Save Changes",
                command=lambda k=key, t=textbox: self.on_button_save_changes(
                    event_id, k, t
                ),
            ).pack(side="right")
            
        self._restore_tab_selection()

    def reload_tree(self):
        events_dir = self.events_dir_var.get()
        self.event_files = self.repo.load_event_files(events_dir)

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
            parent_id = self.tree.insert(
                "", "end", text=filename, values=("file", filename), open=False
            )
            for event_id, event_block in self.event_files[filename].items():
                self.tree.insert(
                    parent_id,
                    "end",
                    text=event_id,
                    values=("event", filename, event_block["id"]),
                )

        for iid in self.tree.get_children(""):
            self._restore_expanded_items(iid, expanded)

        if selected:
            self._restore_selected_item(selected)
    
    def reload_all(self):
        if self.notebook is not None:
            try:
                self.current_tab = self.notebook.index("current")
            except Exception:
                return
        
        self.reload_tree()
        if self.current_event_file is not None and self.current_event_id is not None:
            self.load_event_blocks(self.current_event_file, self.current_event_id)

    # Dialog
    def load_event_template(self) -> str:
        try:
            return TEMPLATE_PATH.read_text(encoding="utf-8")
        except FileNotFoundError:
            messagebox.showerror(
                "Template not found", f"Could not find template file:\n{TEMPLATE_PATH}"
            )
        except Exception as e:
            messagebox.showerror("Error", f"Error reading template file:\n{e}")
        return ""

    def select_event_folder(self) -> str:
        return filedialog.askdirectory(title="Select Event Folder", initialdir="./")

    # Build app
    def _build_gui(self):
        main_pane = tk.PanedWindow(
            self.root, orient="horizontal", sashwidth=2, sashrelief="flat", bg="#d0d0d0"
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
            font=("Segoe UI", 14, "bold"),
        ).grid(row=0, column=0, sticky="w")

        # ROW 1
        ttk.Label(
            main_content,
            text="Use File → Load Events to choose a folder and list its .txt files.",
        ).grid(row=1, column=0, sticky="w", pady=(8, 0))

        # ROW 2
        event_info = ttk.Frame(main_content)
        event_info.columnconfigure(1, weight=1)
        event_info.grid(row=2, column=0, sticky="ew", pady=(8, 4))

        ttk.Label(event_info, text="File:").grid(
            row=0, column=0, sticky="w", pady=(8, 4)
        )

        ttk.Label(event_info, textvariable=self.event_info_file_label_var).grid(
            row=0, column=1, sticky="w"
        )

        self.button_change_id = ttk.Button(
            event_info, text="Change Event ID", command=self.on_button_change_id
        )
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

        file_menu.add_command(label="Load Events", command=self.load_event_tree)
        file_menu.add_command(label="Refresh", command=self.reload_all)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.destroy)

        menubar.add_cascade(label="File", menu=file_menu)
        self.root.config(menu=menubar)

def main():
    parser = EventParser()
    repo = EventRepository(parser)
    
    app = CK3EventApp(repo=repo)
    app.run()

if __name__ == "__main__":
    main()
