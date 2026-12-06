import threading

import customtkinter as ctk
import plotly.graph_objects as go
import webview


class App(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("CustomTkinter + Plotly")
        self.geometry("400x200")

        self.button = ctk.CTkButton(
            self,
            text="Open Interactive Plot",
            command=self.open_plot
        )
        self.button.pack(pady=40)

    def open_plot(self):

        fig = go.Figure()

        fig.add_trace(
            go.Scatter(
                x=list(range(20)),
                y=[i**1.5 for i in range(20)],
                mode="lines+markers",
                name="Series A"
            )
        )

        fig.update_layout(
            title="Interactive Plotly Chart",
            template="plotly_dark",
            height=700,
        )

        # html = fig.to_html(
        #     include_plotlyjs=True,
        #     full_html=True
        # )

        html = """
        <html>
        <head>
        ://cdn.plot.ly/plotly-latest.min.js"></script>
        </head>
        <body>
        <div id="plot"></div>

        <script>
        Plotly.newPlot(
            'plot',
            [{
                x:[1,2,3,4,5],
                y:[10,20,15,30,25]
            }]
        );
        </script>

        </body>
        </html>
        """

        threading.Thread(
            target=self._start_webview,
            args=(html,),
            daemon=True
        ).start()

    def _start_webview(self, html):
        webview.create_window(
            "Plotly Viewer",
            html=html,
            width=1000,
            height=700
        )
        webview.start()


if __name__ == "__main__":
    app = App()
    app.mainloop()