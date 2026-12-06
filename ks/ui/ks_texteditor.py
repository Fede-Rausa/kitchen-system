import ast
from pathlib import Path
import customtkinter as ctk


class notestab(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master)

        self.notes_dir = Path(__file__).resolve().parent / "notes"
        self.notes_dir.mkdir(parents=True, exist_ok=True)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.create_notes_tab()

    def create_notes_tab(self):
        notes_tab = self

        ctk.CTkLabel(
            notes_tab,
            text="Write your notes, save them to a text file, and keep the calculator close at hand.",
            font=("Segoe UI", 12),
            justify="left",
        ).grid(row=0, column=0, sticky="w", padx=10, pady=(10, 4))

        self.calculator_toggle = ctk.CTkSwitch(
            notes_tab,
            text="Show calculator",
            command=self.toggle_calculator_panel,
        )
        self.calculator_toggle.select()
        self.calculator_toggle.grid(row=1, column=0, sticky="w", padx=10, pady=(0, 8))

        self.calculator_panel = ctk.CTkFrame(notes_tab)
        self.calculator_panel.grid(row=2, column=0, sticky="ew", padx=10, pady=(0, 10))
        self.calculator_panel.grid_columnconfigure(0, weight=1)

        self.grid_rowconfigure(2, weight=0)
        self.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(
            self.calculator_panel,
            text="Calculator",
            font=("Segoe UI", 14, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=10, pady=(10, 4))

        self.formula_entry = ctk.CTkEntry(
            self.calculator_panel,
            placeholder_text="((10000)**(1/2) + 7*5 - 1)/2",
            font=("Segoe UI", 13),
        )
        self.formula_entry.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 6))

        button_row = ctk.CTkFrame(self.calculator_panel)
        button_row.grid(row=2, column=0, sticky="ew", padx=10, pady=(0, 8))
        button_row.grid_columnconfigure(0, weight=1)

        ctk.CTkButton(button_row, text="Compute", command=self.compute_expression).grid(
            row=0, column=0, sticky="w", padx=(0, 6)
        )
        ctk.CTkButton(button_row, text="Use in notes", command=self.append_result_to_notes).grid(
            row=0, column=1, sticky="w"
        )

        self.result_var = ctk.StringVar(value="Result: ")
        self.result_label = ctk.CTkLabel(
            self.calculator_panel,
            textvariable=self.result_var,
            font=("Segoe UI", 13, "bold"),
        )
        self.result_label.grid(row=3, column=0, sticky="w", padx=10, pady=(0, 8))

        self.text_area = ctk.CTkTextbox(notes_tab, wrap="word", height=260)
        self.text_area.grid(row=3, column=0, sticky="nsew", padx=10, pady=(0, 10))

        controls_frame = ctk.CTkFrame(notes_tab)
        controls_frame.grid(row=4, column=0, sticky="ew", padx=10, pady=(0, 10))
        controls_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(controls_frame, text="File name:").grid(row=0, column=0, sticky="w", padx=(0, 6))
        self.file_name_entry = ctk.CTkEntry(controls_frame, width=180)
        self.file_name_entry.grid(row=0, column=1, sticky="ew")

        self.note_files = self.list_note_files()
        self.file_dropdown = ctk.CTkOptionMenu(
            controls_frame,
            values=self.note_files,
            command=self.load_selected_note,
        )
        self.file_dropdown.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))

        buttons_frame = ctk.CTkFrame(notes_tab)
        buttons_frame.grid(row=5, column=0, sticky="ew", padx=10, pady=(0, 6))
        buttons_frame.grid_columnconfigure(0, weight=1)
        buttons_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkButton(buttons_frame, text="Save", command=self.save_note).grid(
            row=0, column=0, sticky="ew", padx=(0, 6)
        )
        ctk.CTkButton(buttons_frame, text="Clear", command=self.clear_note).grid(
            row=0, column=1, sticky="ew"
        )

        self.status_label = ctk.CTkLabel(notes_tab, text="Ready to save a note.")
        self.status_label.grid(row=6, column=0, sticky="w", padx=10, pady=(0, 6))

        if self.note_files:
            self.file_dropdown.set(self.note_files[0])
            self.load_selected_note(self.note_files[0])


    def toggle_calculator_panel(self):
        if self.calculator_toggle.get():
            self.calculator_panel.grid()
            self.grid_rowconfigure(2, weight=0)
            self.grid_rowconfigure(3, weight=1)
            self.text_area.grid(row=3, column=0, sticky='nsew')
        else:
            self.calculator_panel.grid_remove()
            self.grid_rowconfigure(2, weight=1)
            self.grid_rowconfigure(3, weight=0)
            self.text_area.grid(row=2, column=0, sticky='nsew')

    def compute_expression(self):
        expression = self.formula_entry.get().strip()
        if not expression:
            self.result_var.set("Result: enter a formula")
            return

        try:
            value = self._evaluate_expression(expression)
            self.result_var.set(f"Result: {value}")
        except Exception as exc:
            self.result_var.set(f"Result: {exc}")


    def append_result_to_notes(self):
        expression = self.formula_entry.get().strip()
        result_text = self.result_var.get().replace("Result: ", "", 1)
        if not expression:
            return

        entry_text = self.text_area.get("1.0", "end").rstrip()
        if entry_text:
            new_line = f"\n{expression} = {result_text}"
        else:
            new_line = f"{expression} = {result_text}"

        self.text_area.insert("end", new_line)
        self.text_area.see("end")
        self.status_label.configure(text="Added the expression and result to the note.")

    def clear_note(self):
        self.text_area.delete("1.0", "end")
        self.status_label.configure(text="Editor cleared.")

    def save_note(self):
        name = self.file_name_entry.get().strip()
        if not name:
            name = self.file_dropdown.get()

        if not name:
            self.status_label.configure(text="Please choose or type a file name.")
            return

        if not name.endswith(".txt"):
            name = f"{name}.txt"

        target_path = self.notes_dir / name
        content = self.text_area.get("1.0", "end")
        target_path.write_text(content, encoding="utf-8")

        self.note_files = self.list_note_files()
        self.file_dropdown.configure(values=self.note_files)
        self.file_dropdown.set(name)
        self.file_name_entry.delete(0, "end")
        self.file_name_entry.insert(0, name)
        self.status_label.configure(text=f"Saved note to {target_path.name}.")

    def load_selected_note(self, selected_name):
        if not selected_name:
            return

        target_path = self.notes_dir / selected_name
        if target_path.exists():
            self.text_area.delete("1.0", "end")
            self.text_area.insert("1.0", target_path.read_text(encoding="utf-8"))
            self.file_name_entry.delete(0, "end")
            self.file_name_entry.insert(0, selected_name)
            self.status_label.configure(text=f"Loaded {selected_name}.")

    def list_note_files(self):
        return sorted([path.name for path in self.notes_dir.glob("*.txt")])

    def _evaluate_expression(self, expression):
        expression = expression.replace('^', '**')
        tree = ast.parse(expression, mode="eval")
        return self._eval_node(tree.body)

    def _eval_node(self, node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp):
            left = self._eval_node(node.left)
            right = self._eval_node(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right
            if isinstance(node.op, ast.FloorDiv):
                return left // right
            if isinstance(node.op, ast.Mod):
                return left % right
            if isinstance(node.op, ast.Pow):
                return left ** right
            raise ValueError("Unsupported operator")
        if isinstance(node, ast.UnaryOp):
            value = self._eval_node(node.operand)
            if isinstance(node.op, ast.UAdd):
                return +value
            if isinstance(node.op, ast.USub):
                return -value
            raise ValueError("Unsupported unary operator")
        raise ValueError("Unsupported expression")


