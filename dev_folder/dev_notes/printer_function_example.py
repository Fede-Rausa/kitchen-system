

    def stampa_fattura(self):

        printer_name = self.printer_name.get()

        if printer_name != 'No Printer':

            Qvet, Svet, Pvet, sconto, sconto0, discount_c, prezzoBase, prezzoFattura = self.calcola_fattura()
            clientID = self.NOME.get()
            note = self.NOTE.get("1.0","end-1c")#.replace("\n", "")
            
            #printer_name = "paninoteca"   #to print with the thermal printer
            #printer_name = "Microsoft Print to PDF"    #to create a pdf file


            #try:
                # Controllo se la stampante esiste
            printers = [p[2] for p in win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL)]
            if printer_name not in printers:
                messagebox.showerror(f"Stampante '{printer_name}' non trovata")
                raise RuntimeError(f"Stampante '{printer_name}' non trovata")
            else:
                dc = win32ui.CreateDC()
                dc.CreatePrinterDC(printer_name)

                # === INIZIO DOCUMENTO
                dc.StartDoc("Scontrino Moderno")
                dc.StartPage()

                y = 0
                printerFormat = self.printerFormat

                for id in list(printerFormat.keys()):

                    t = printerFormat[id]['boxType']

                    if t != 'draw_with_text_ASCII':
                        row_font = win32ui.CreateFont({"name": printerFormat[id]['fontfamily'], 
                                                    "height": printerFormat[id]['fontsize'], 
                                                    "weight": printerFormat[id]['fontweight']})
                        dc.SelectObject(row_font)
                    else:
                        row_font = win32ui.CreateFont({"name": printerFormat[id]['fontfamily'], 
                                                    "height": printerFormat[id]['fontsize'], 
                                                    "weight": 400})
                        dc.SelectObject(row_font)



                    if t == 'total discount':
                        s = printerFormat[id]['prev'] + str(np.round(sconto, 2)) + printerFormat[id]['post']
                        y += printerFormat[id]['topspace']
                        dc.TextOut(printerFormat[id]['leftspace'] , y, s)


                    if t == 'total price':
                        s = printerFormat[id]['prev'] + str(np.round(prezzoFattura, 2)) + printerFormat[id]['post']
                        y += printerFormat[id]['topspace']
                        dc.TextOut(printerFormat[id]['leftspace'] , y, s)

                    if t == 'order id':
                        s = printerFormat[id]['prev'] + clientID + printerFormat[id]['post']
                        y += printerFormat[id]['topspace']
                        dc.TextOut(printerFormat[id]['leftspace'] , y, s)

                    if t == 'timestamp':
                        tformat = '%Y/%m/%d %H:%M:%S.'
                        s = printerFormat[id]['prev'] + datetime.now().strftime(tformat) + printerFormat[id]['post']
                        y += printerFormat[id]['topspace']
                        dc.TextOut(printerFormat[id]['leftspace'] , y, s)

                    if t == 'textBox':
                        mystr = printerFormat[id]['text']
                        str_list = mystr.split('\n')
                        y += printerFormat[id]['topspace']

                        for s in str_list:
                            y += printerFormat[id]['linespace']
                            dc.TextOut(printerFormat[id]['leftspace'] , y, s)


                    if t == 'draw_with_text_ASCII':
                        #the font has to be width-fixed, as Courier New, Consolas, Lucida Console

                        mystr = printerFormat[id]['text']

                        str_list = mystr.split('\n')
                        y += printerFormat[id]['topspace']

                        # Get text metrics to calculate proper line spacing
                        text_metrics = dc.GetTextMetrics()
                        font_height = text_metrics['tmHeight']      # Total height of font
                        external_leading = text_metrics['tmExternalLeading']  # Recommended extra space

                        # Calculate dynamic gap - font height plus some extra spacing
                        gap = font_height + external_leading # + 2  # Add 2 pixels for extra spacing

                        for s in str_list:
                            y += gap
                            dc.TextOut(printerFormat[id]['leftspace'] , y, s)



                    if t == 'noteBox':
                        mystr = printerFormat[id]['prev'] + note + printerFormat[id]['post']
                        str_list = mystr.split('\n')
                        y += printerFormat[id]['topspace']
                        for s in str_list:
                            y += printerFormat[id]['linespace']
                            dc.TextOut(printerFormat[id]['leftspace'] , y, s)


                    if t == 'prodBox':
                        y += printerFormat[id]['topspace']
                        for i, qty in enumerate(Qvet):
                            if not printerFormat[id]['show_unpurchased']:
                                if qty > 0:

                                    s = ''
                                    prodotto = self.impo.iloc[i]['prodotto']
                                    s += printerFormat[id]['prev']
                                    s += prodotto
                                    s += printerFormat[id]['in0']
                                    if printerFormat[id]['show_quantity']:
                                        s += str(qty)
                                    s += printerFormat[id]['in1']
                                    if printerFormat[id]['show_price']:
                                        prezzo = np.round(self.impo.iloc[i]['prezzo']*qty, 2)
                                        s += str(prezzo)
                                    s += printerFormat[id]['post']

                                    y += printerFormat[id]['linespace']
                                    dc.TextOut(printerFormat[id]['leftspace'] , y, s)
                            else:
                                s = ''
                                prodotto = self.impo.iloc[i]['prodotto']
                                s += printerFormat[id]['prev']
                                s += prodotto
                                s += printerFormat[id]['in0']
                                if printerFormat[id]['show_quantity']:
                                    s += str(qty)
                                s += printerFormat[id]['in1']
                                if printerFormat[id]['show_price']:
                                    if printerFormat[id]['show_quantity']:
                                        prezzo = np.round(self.impo.iloc[i]['prezzo'], 2)
                                        s += str(prezzo)
                                    else:
                                        prezzo = np.round(self.impo.iloc[i]['prezzo']*qty, 2)
                                        s += str(prezzo)                                            
                                s += printerFormat[id]['post']

                                y += printerFormat[id]['linespace']
                                dc.TextOut(printerFormat[id]['leftspace'] , y, s)


                # === FINE DOCUMENTO ===
                dc.EndPage()
                dc.EndDoc()

            #safety rest
            time.sleep(0.1) 
