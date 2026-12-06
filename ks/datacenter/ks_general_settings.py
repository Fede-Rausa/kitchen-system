import os
import json


class settings():
    def __init__(self):
        
        self.settings_path = "data\\json"
        self.filename = 'settings'
        self.file_path = f'{self.settings_path}\\{self.filename}.json'

        self.setup_settings()

    def default_settings(self):
        return {
            'currency' : '€',
            'spinbox_register' : True,
            'color_by_category' : False,
            'vintage_palette' : True,
            'register_columns' : 2
        }
    
    def setup_settings(self):
        if os.path.exists(self.settings_path):
            if os.path.exists(self.file_path):
                with open(self.file_path, 'r') as f:
                    self.settings = json.load(f)
                    print(self.settings)
            else:
                self.settings = self.default_settings()
                with open(self.file_path, 'w') as f:
                    json.dump(self.settings, f)
        else:
            os.makedirs(self.settings_path)
            self.settings = self.default_settings()
            with open(self.file_path, 'w') as f:
                json.dump(self.settings, f)
