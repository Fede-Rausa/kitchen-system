import customtkinter as ctk
from ks.ui.ks_cassa import cassa
from ks.ui.ks_products import products
from ks.ui.ks_texteditor import notestab
from ks.ui.ks_navbar import navbar

class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("my app")
        self.geometry("450x300")
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.build_all()


    def build_all(self):
        self.container = ctk.CTkFrame(self)
        
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        self.cassa = cassa(self.container)
        self.products = products(self.container)
        self.notebook = notestab(self.container)

        windict = {'orders': self.cassa, 'products' : self.products, 
                   'notebook': self.notebook}
        self.navbar = navbar(self, windict)

        self.container.pack(fill="both", expand=True)
        self.cassa.grid(row=0, column=0, sticky="nsew")
        self.products.grid(row=0, column=0, sticky="nsew")
        self.notebook.grid(row=0, column=0, sticky="nsew")
        self.cassa.tkraise()

    def set_theme(self, theme = 'light'):
        ctk.set_appearance_mode(theme)

    def set_colortheme(self, theme = 'blue'):
        ctk.set_default_color_theme(theme)
        self.destroy_all()
        self.build_all()

    def quit(self):
        return super().quit()

    def destroy_all(self):
        self.cassa.destroy()
        self.products.destroy()
        self.container.destroy()
        self.notebook.destroy()
        self.navbar.destroy()



if __name__ == "__main__":
    app = App()
    app.mainloop()



