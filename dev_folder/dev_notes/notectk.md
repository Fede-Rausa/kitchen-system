

button:

button = customtkinter.CTkButton(app, text="my button", command=button_callback)
button.grid(row=0, column=0, padx=20, pady=20, sticky='ew')
#, sticky='ns') #sticky='nws')#, sticky='ewns')#, sticky='s')


.grid arguments:

row, col: indexes of the widget in the window
padx, pady: distances gap between the widget and the other
they can be tuples of two args to specify two different paddings:
padx = (0, 20) applies the padding only on the right
pady = (10, 5) applies a different padding above and below

sticky:
sticky='ew' : makes the button sideds expand to east and west.
sticky='ewns' : makes the button sideds expand to all sides
sticky='' : default, the wide
sticky='w' : attach the button to the west side of the window


