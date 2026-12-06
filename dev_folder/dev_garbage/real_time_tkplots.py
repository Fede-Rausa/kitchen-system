import customtkinter as ctk
import numpy as np

from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import (
    FigureCanvasTkAgg,
    NavigationToolbar2Tk
)


# -------------------------
# CustomTkinter Setup
# -------------------------
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

app = ctk.CTk()
app.title("Real-Time Data Visualization Dashboard")
app.geometry("900x600")

# -------------------------
# Main Grid Configuration
# -------------------------
app.grid_rowconfigure(0, weight=1)     # plot area expands
app.grid_rowconfigure(1, weight=0)     # controls
app.grid_columnconfigure(0, weight=1)

# -------------------------
# Variables
# -------------------------
running = False
x_data = []
y_data = []

# -------------------------
# Matplotlib Figure
# -------------------------
fig = Figure(figsize=(8, 5), dpi=100)
ax = fig.add_subplot(111)

line, = ax.plot([], [], color="cyan", linewidth=2, label="Live Feed")

ax.set_title("Real-Time Data Plot")
ax.set_xlabel("Time")
ax.set_ylabel("Value")
ax.set_ylim(0, 100)
ax.legend()

# -------------------------
# Plot Frame
# -------------------------
plot_frame = ctk.CTkFrame(app)
plot_frame.grid(
    row=0,
    column=0,
    sticky="nsew",
    padx=10,
    pady=10
)

plot_frame.grid_rowconfigure(0, weight=1)
plot_frame.grid_columnconfigure(0, weight=1)

# -------------------------
# Canvas
# -------------------------
canvas = FigureCanvasTkAgg(fig, master=plot_frame)
canvas.draw()

canvas_widget = canvas.get_tk_widget()
canvas_widget.grid(
    row=0,
    column=0,
    sticky="nsew"
)

# -------------------------
# Toolbar
# -------------------------
toolbar = NavigationToolbar2Tk(
    canvas,
    plot_frame,
    pack_toolbar=False ##by default it uses the pack system, but we are using grid
)
toolbar.update()


toolbar.grid(
    row=1,
    column=0,
    sticky="ew"
)

# -------------------------
# Controls Frame
# -------------------------
control_frame = ctk.CTkFrame(app)

control_frame.grid(
    row=1,
    column=0,
    sticky="ew",
    padx=10,
    pady=(0, 10)
)

control_frame.grid_columnconfigure(0, weight=1)

status_label = ctk.CTkLabel(
    control_frame,
    text="Status: Stopped",
    text_color="red"
)

status_label.grid(
    row=0,
    column=0,
    sticky="w",
    padx=10,
    pady=10
)

# -------------------------
# Plot Update Function
# -------------------------
def update_plot():
    global running

    if running:
        x_data.append(len(x_data))
        y_data.append(np.random.randint(0, 100))

        if len(y_data) > 50:
            x_data.pop(0)
            y_data.pop(0)

        line.set_data(range(len(y_data)), y_data)

        ax.set_xlim(0, max(50, len(y_data)))

        canvas.draw()

        app.after(200, update_plot)

# -------------------------
# Start / Stop Functions
# -------------------------
def start_plot():
    global running

    if not running:
        running = True

        status_label.configure(
            text="Status: Running",
            text_color="lime"
        )

        update_plot()


def stop_plot():
    global running

    running = False

    status_label.configure(
        text="Status: Stopped",
        text_color="red"
    )

# -------------------------
# Buttons
# -------------------------
start_button = ctk.CTkButton(
    control_frame,
    text="Start",
    command=start_plot
)

start_button.grid(
    row=0,
    column=2,
    padx=5,
    pady=10
)

stop_button = ctk.CTkButton(
    control_frame,
    text="Stop",
    command=stop_plot
)

stop_button.grid(
    row=0,
    column=1,
    padx=5,
    pady=10
)

# -------------------------
# Run App
# -------------------------
app.mainloop()