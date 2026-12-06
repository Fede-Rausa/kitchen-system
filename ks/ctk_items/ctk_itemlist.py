import customtkinter as ctk


class ItemRow(ctk.CTkFrame):
    """A single item row widget using CustomTkinter."""
    def __init__(self, parent, custom_widget, on_delete_callback, on_drag_motion_callback, widget_args=None, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.on_delete_callback = on_delete_callback
        
        # 1. Drag Handle
        # Using fg_color to give it a distinct box look that works in light/dark mode
        self.drag_handle = ctk.CTkLabel(self, text=" ↕ ", cursor="fleur", fg_color=("gray70", "gray30"), width=30)
        self.drag_handle.pack(side="left", fill="y", padx=5, pady=5)
        
        # Bind the motion event for drag-and-drop
        self.drag_handle.bind("<B1-Motion>", lambda event: on_drag_motion_callback(event, self))
        

        # 2. custom widget
        new = custom_widget(self, widget_args)
        new.pack(side="left", fill="x", expand=True, padx=5, pady=5)
        self.get = new.get

        # 2. Text Entry for Product Name
        # self.entry = ctk.CTkEntry(self, placeholder_text="Product Name")
        # self.entry.pack(side="left", fill="x", expand=True, padx=5, pady=5)
        
        # # 3. Dropdown (Combobox) for Tags
        # self.dropdown = ctk.CTkComboBox(self, values=available_tags, state="readonly", width=150)
        # self.dropdown.pack(side="left", padx=5, pady=5)
        # if available_tags:
        #     self.dropdown.set(available_tags[0]) # Set default selection
            
        # 4. Remove Button
        self.remove_btn = ctk.CTkButton(
            self, text="X", width=30, 
            fg_color="#D32F2F", hover_color="#B71C1C", # Red colors
            command=self._delete_self
        )
        self.remove_btn.pack(side="right", padx=5, pady=5)

    def _delete_self(self):
        """Triggers the callback to remove this widget from the main list."""
        self.on_delete_callback(self)


class ItemListWidget(ctk.CTkFrame):
    """The main widget containing the Add button and the CTkScrollableFrame."""
    def __init__(self, parent, custom_widget, default_widget_args, item_name='Item', initial_data=None, *args, **kwargs):
        # Setting fg_color="transparent" so it blends seamlessly into the main window
        super().__init__(parent, fg_color="transparent", *args, **kwargs)
        self.item_rows = []
        self.custom_widget = custom_widget
        self.initial_data = list(initial_data or [])
        self.default_widget_args = dict(default_widget_args or {})
        
        # Add Button
        self.add_button = ctk.CTkButton(
            self, text="+ Add " + item_name, 
            #fg_color="#388E3C", hover_color="#2E7D32", # Green colors
            command=lambda a=self.default_widget_args : self.add_item(widget_args=a)
        )
        self.add_button.pack(fill="x", pady=(0, 10))
        
        # Built-in CustomTkinter Scrollable Frame
        self.scroll_container = ctk.CTkScrollableFrame(self)
        self.scroll_container.pack(fill="both", expand=True)

        self._populate_initial_items()

    def add_item(self, widget_args=None):
        """Creates a new ItemRow and adds it to the list."""
        if widget_args is None:
            widget_args = {}
        elif isinstance(widget_args, dict):
            widget_args = dict(widget_args)
        else:
            widget_args = dict(widget_args)

        new_item = ItemRow(
            self.scroll_container, # Add directly to the scroll container
            custom_widget = self.custom_widget,
            on_delete_callback = self.remove_item,
            on_drag_motion_callback = self.handle_drag,
            widget_args = widget_args
        )
        new_item.pack(fill="x", pady=3, padx=2)
        self.item_rows.append(new_item)

    def _populate_initial_items(self):
        for row_data in self.initial_data:
            merged_args = dict(self.default_widget_args)
            if isinstance(row_data, dict):
                merged_args.update(row_data)
            self.add_item(widget_args = merged_args)

    def refresh_from_data(self, data):
        self.clear_items()
        self.initial_data = list(data or [])
        self._populate_initial_items()

    def clear_items(self):
        for item in list(self.item_rows):
            item.destroy()
            self.item_rows.remove(item)

    def remove_item(self, item_widget):
        """Destroys the widget and removes it from the tracking list."""
        item_widget.destroy()
        self.item_rows.remove(item_widget)

    def handle_drag(self, event, dragged_item):
        """Handles the logic for reordering widgets when dragged."""
        mouse_y = event.widget.winfo_rooty() + event.y
        dragged_index = self.item_rows.index(dragged_item)
        
        for i, item in enumerate(self.item_rows):
            if item == dragged_item:
                continue
            
            item_y = item.winfo_rooty()
            item_height = item.winfo_height()
            
            if item_y < mouse_y < (item_y + item_height):
                # Swap elements in our tracking list
                self.item_rows[dragged_index], self.item_rows[i] = self.item_rows[i], self.item_rows[dragged_index]
                self._repack_items()
                break

    def _repack_items(self):
        """Unpacks and repacks all widgets to reflect their new order."""
        for item in self.item_rows:
            item.pack_forget()
        for item in self.item_rows:
            item.pack(fill="x", pady=3, padx=2)

    def get_data(self):
        """Extracts the data from all rows into a list of dictionaries."""
        data = []
        for item in self.item_rows:
            data.append(item.get())
        return data