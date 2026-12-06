from CTkMenuBarPlus import CTkMenuBar, CustomDropdownMenu


class navbar(CTkMenuBar):
    def __init__(self, master, windict):
        super().__init__(master)
        self.app = master

        settings = self.add_cascade("system")

        dropdown1 = CustomDropdownMenu(widget=settings)
        dropdown1.add_option("quit", command=self.app.quit)

        submenu11 = dropdown1.add_submenu("mode")
        modes = ['dark', 'light']
        for m in modes:
            submenu11.add_option(m, command=lambda theme = m: self.app.set_theme(theme))

        submenu12 = dropdown1.add_submenu("theme")
        themes = ["blue", "dark-blue", "green", "gold"]
        for t in themes:
            submenu12.add_option(t, command=lambda theme = t: self.app.set_colortheme(theme))

        for win in windict.keys():
            frame = windict[win]
            self.add_cascade(win, postcommand=lambda f=frame: f.tkraise())


    

