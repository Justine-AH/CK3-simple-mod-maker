import tkinter as tk
from tkinter import ttk

def modify_event_id_dialog(parent, namespace: str, current_id: str):
    win = tk.Toplevel(parent)
    validate = (win.register(lambda text: text.isdigit() or text == ""), "%P")
    win.title("Change Event ID")
    win.geometry("250x120")
    win.minsize(250, 120)
    win.maxsize(250, 120)
    win.geometry("400x200")
    win.grab_set()
    
    win.columnconfigure(0, weight=1)
    win.columnconfigure(1, weight=1)

    ttk.Label(win, text="Namespace:").grid(row=0, column=0, sticky="e", padx=5, pady=5)
    ttk.Label(win, text=namespace).grid(row=0, column=1, sticky="w", padx=5, pady=5)

    ttk.Label(win, text="ID:").grid(row=1, column=0, sticky="e", padx=5, pady=5)
    event_id_field = ttk.Entry(win, width=20, validate="key", validatecommand=validate)
    event_id_field.insert(0, current_id)
    event_id_field.grid(row=1, column=1, sticky="w", padx=5, pady=5)

    result = {"id": current_id}
    
    btn_frame = ttk.Frame(win)
    btn_frame.grid(row=2, column=0, columnspan=2, pady=10)
    
    def ok():
        result["id"] = event_id_field.get()
        win.destroy()
        
    def cancel():
        event_id_field.delete(0, tk.END)
        win.destroy()

    ttk.Button(btn_frame, text="Cancel", command=cancel).grid(row=2, column=0, pady=8)
    ttk.Button(btn_frame, text="Save", command=ok).grid(row=2, column=1, pady=8)

    win.wait_window()
    return result["id"]
