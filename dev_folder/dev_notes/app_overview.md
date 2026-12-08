

# kitchen system

ks è un progetto di app desktop costruita in python con customtkinter che deve unire le esigenze di una comune cassa per ristorante con quelle di un modello semantico robusto che consenta di fare un'analisi dei dati delle vendite avanzata e aggiornabile. I dati dell'app sono in buona parte salvati dentro le tabelle del modello semantico.
Le tabelle di tipo fact invoices e product_orders raccolgono i principali fatti delle vendite. Tutte le altre tabelle servono per ampliare le analisi e definire ulteriori funzionalità dell'app (ad esempio i voucher).

La struttura dei dati deve supportare la possibilità:

- di aggiornare le impostazioni dell'applicazione direttamente dall'interfaccia ui (es: cambiare i prezzi dei prodotti, o aggiungere nuovi prodotti o nuovi menu sconto, senza generare bug e contraddizioni)

- di fare un'analisi approfondita con SQL (l'engine dei dati è polars)

- di integrare possibili previsioni di valori aggregati futuri con scikit-learn e time series


Dentro il file ks_schema.dbml è descritta nel dettaglio la struttura dei dati che stanno dietro l'app.

L'app presenta queste principali componenti (ui e non), che sono illustrate di seguito.

Il codice deve funzionare e al contempo essere minimale (ma ben commentato).

# librerie utilizzate 

Ecco alcuni requirements che sono effettivamente richiesti.

customtkinter
polars (sql editor e data management)
CTkMessagebox
win32printing
matplotlib (plot editor)
CTkMenuBarPlus
CTkColorPicker (product categories)

Probabilmente è richiesto anche scikit-learn per il machine learning editor

Possono esserne utilizzate altre, ma solo se assolutamente necessario e utile.


# gestione dati

Tutto il database locale dell'app dovrebbe considerarsi la cartella dei csv, con gestione di polars.
Lo schema è descritto da ks_schema.dbml .
Si dovrebbero poter creare nuove tabelle, e al loro interno nuove colonne calcolate o colonne previsione, utilizzando il SQL editor e il machine learning editor. 
All'utente deve essere data una struttura dei dati inizialmente rigida e non modificabile, ma anche la possibilità di creare sopra di essa qualsiasi layer di analisi egli voglia, con colonne e tabelle calcolate liberamente usando SQL o una serie di step di codice SQL


# Interfaccie UI

## gestione progetti

gestione progetti (pannello in sessione di apertura): create new project | open project | create demo project | delete project | merge projects


Con create demo project si crea un progetto di demo con dati inventati.
Con create new si creano tabelle vuote, senza dati.
Con merge projects si selezionano due o più progetti esistenti, si crea una nuova tabella projects (colonne: prject id, project name) e si aggiunge la colonna project id a tutte le tabelle di tutti i progetti. Infine si crea una pk composita per tutte le tabelle, utilizzando la pk di ciascuna con la colonna project id (unione di strighe con separatore o operazione matematica?).


Ogni progetto è una cartella autonoma presente dentro projects, dove projects è nella stessa folder in cui si trova il file .exe / il venv python. Dentro projects ogni cartella è un progetto, ed è nominata con il nome del progetto.

Ogni cartella progetto ha questa struttura:

projects/ilmioprogetto:
- csv (cartella in cui le tabelle sono salvate come csv separati da ; oppure da tab oppure da |)
- json (cartella in cui sono salvati tutti i file json delle diverse impostazioni)
- notes (cartella di .md o .txt con i file creati dal panel notebook)
- PowerBI (cartella in cui vengono salvati uno o più report .pbip o .pbix con il modello semantico creato di default associato ai file csv)

dentro: json:
- settings.json (impostazioni generali: valuta, thema di default, separatore nei csv, altro..)
- schema.json (struttura dello schema delle tabelle salvate in csv: quali sono le colonne e le chiavi di ciascuna. Non è necessario ma può essere essenziale per controlli sui dati o cambiamenti strutturali)
- receipts_templates (templates json per scontrini)
- voucher_templates (templates json per vouchers)
- saved_queries.json (query select del sql_editor salvate tutte in un singolo file json: nome della query, testo della query, se la query è associata a un csv salvato, descrizione)
- saved_plots.json (dati per il plot_editor con le istruzioni per generare i plot salvati: nome plot, tipo grafico (pie, line, barplot, hist, boxplot), tabella di input, query di input se richiesta, parametri del grafico, parametri da chiedere all'utente (come number of bins per un istogramma))
- ogni altra cosa che va salvata come json e che richiede tanto spazio da non potersi ragionevolmente mettere dentro settings.json


## invoice register 

è l'interfaccia più complessa. Si compone di 3 pannelli centrali illustrati di seguito.

### invoice metadata

è il pannello corrispondente a una riga di invoices. 

Presenta:

- label automatici (invoice id, n of products, base price, total discounts, final price, date (editabile ma con valore di default)) calcolati in parte dagli altri pannelli dentro invoice register

- oggetti di input manuale (all orders as voucher, notes, customer name, table id, payment method, special discount)

- i pulsanti clear (pulisce l'interfaccia, riportando tutti o parte dei widget di input in invoice register, non impatta sui dati) e confirm (prima salva i dati registrati (in append per record type su new invoice, oppure in update per record type su update invoice, per tutte le tabelle coinvolte), e poi chiama le stesse funzionalità di clear)


### record type

In basso, un dropdown fa scegliere tra:

- new invoice (auto genera un nuovo invoice id = max(invoice_id)+1 da assegnare al prossimo ordine)

- update invoice (richiede di selezionare un invoice_id tra quelli esistenti nella tabella invoices)

è presente anche un pulsante: delete last invoice (semplice tasto che se premuto fa aprire un alert: confirm you want to delete invoice with invoice_id x and with n of products y ? OK | cancel)


### main canvas

è un pannello che ne comprende altri tre, tra i quali è possibile switchare, e che vanno visti nel dettaglio.

Il loro principale obiettivo è sostenere il calcolo

final_price = base_price - total_discounts 

dove

base_price = sum (product_qty * product_price) 

total_discounts = menu_discounts + special_discount + voucher_discounts 



#### order products

Comprende diversi boxes/frames, uno per ogni categoria di prodotto (da categories) .
Dentro ogni category ci sta uno spinbox widget per ogni prodotto di quella categoria.
Il widget conta quanti ordini vengono fatti per ogni prodotto

#### menu

Ci sono diversi sconti menu, anche questi organizzati come spinboxes (uno per tipo di menu, da menu_discount).
Questa schermata dovrebbe ricevere un autofill basato sui valori inseriti dentro order products.
La tabella menu_rules associa a ciascun menu una serie di prodotti che devono essere aggiunti all'ordine affinché il menu sia applicabile. Se un menu è applicabile, si applica il suo sconto all'ordine complessivo.
Se diversi menu sono applicabili, si calcola un ordine "fantasma" ovvero un dizionario python {'nome prodotto' : order quantity} e se vale una combinazione di prodotti per fare un menu, si rimuove di qty il count di ogni item presente nella lista, finché nessun menu è più applicabile.
Questa schermata consente comunque all'utente di disabilitare l'autofill e di inserire manualmente i conteggi dei menu validi (se un menu applica uno sconto di 2€ e seleziono 5 menu, si applica uno sconto pari a 10€ da aggiungere a total_discounts. 
)


#### voucher

Questo pannello si divide a sua volta in 2 pannelli, 
i quali tuttavia fanno riferimento alla stessa lista di vouchers.
C'è una lista di spinbox, uno per ogni voucher possibile (da voucher_types).
Ogni voucher aggiunge a total_discounts il suo valore value
I voucher si possono dividere in questi tipi:

- product voucher : vale il prezzo di un prodotto specifico 

- menu voucher : vale il prezzo di un menu 

- fixed import : il voucher può semplicemente essere selezionato in quantità arbitraria dall'utente. Il suo prezzo e il suo valore sono inseriti dentro la schermata dimension_settings

Quando l'utente clicca confirm dell'ordine, per ogni voucher si stampa il suo receipt template corrispondente, oltre ovviamente al receipt dell'invoice.

##### use voucher

Impatta su total_discount. I voucher sono soggetti a vincoli con le altre due schermate dentro main canvas

products voucher è usabile solo se la spinbox del prodotto in order products ha qty >= qty_product_voucher 

Per menu voucher anche la spinbox dentro menu corripsondente deve avere qty >= qty_menu_voucher

Si aggiungono a total_discounts con ammontare in voucher_types.value

##### buy voucher

Qui tutti i voucher presenti in voucher_types sono presenti e sono selezionabili in quantità arbitraria. 

Impattano stavolta su base price con il loro valore voucher_types.price.

Per ogni voucher, la stampante collegata (selezionata in printer editor da un menu a tendina) deve stampare il template corrispondente (da voucher_types.printer_template)

## general settings

Tutte le info qui selezionate vengono salvate in settings.json

Si seleziona qui la stampante da collegare (di default nessuna) e il numero di stampe degli scontrini (di default 1).

Si seleziona qui la valuta utilizzata (£, $, € ...) che si affianca ai label di prezzi e ammontari monetari.

Si selezionano tutte le altre info "superflue" ma allo stesso tempo essenziali, che non dovrebbero essere fissate di default nel codice ma rese personalizzabili (es: dark theme vs light theme, colore dei pulsanti, ecc..).


## dimension_settings

Qui vengono compilate dall'utente le tabelle dimensionali in sottoschede separate. Per ogni item di ogni dimensione è presente anche un flag booleano is_active che dice se un item è utilizzato o meno dentro invoice register e le altre funzionalità oppure no.

Le dimensioni devono ricevere degli input sulla base del contenuto delle tabelle corrispondenti (vedi ks_schema.dbml).

dimensioni editabili:
- products : nomi dei prodotti e prezzi
- category : scrivi i nomi e seleziona con color picker i colori delle categorie
- voucher : lista i tipi di voucher, 
- menu : aggiungi i menu e le regole di prodotto di ciascuno (per quali prodotti è congiuntamente richiesta la presenza affinché la condizione del menu sia soddisfatta)
- ingredients : nome, prezzo unitario, unità di misura
- recipes : un prodotto può avere più ricette diverse. Ogni riga di ogni ricetta dice quale prodotto consente di preparare. Ogni riga della tabella che collega recipes a ingredients dice quali ingredienti sono utilizzati in ogni ricetta e in che misura.
- expenses e inventory degli ingredienti




## printer editor

Qui si edita la struttura dei file json che definisce una lista di oggetti che descrivono la struttura dello scontrino.
Si usano le librerie win32print e win32ui. Esempio in printer_function_example.py e in printerFormat.json.


## notebook

semplice editor di testo per i file md (senza formattazione in customtkinter) o txt presenti nella folder notes. Qui si possono creare, rinominare o cancellare i file in questa folder.
Si integra anche una calcolatrice (campo di testo in cui si digitano espressioni lunghe) e la possibilità di aggiungere le espressioni inserite nella calcolatrice direttamente nel testo.


## export panel

Qui si deve dare la possibilità all'utente di esportare tutte le tabelle verso un modello power bi (pbip) creato localmente e anche di esportare una, tutte o alcune tabelle selezionate dentro un semplice file excel.
Due funzionalità di export quindi.

## statistical package

### SQL editor

In questa pagina si emula un editor sql. In un pannello laterale si devono poter vedere i nomi delle tabelle, e cliccando su ciascuna vedere i nomi e i tipi di variabile delle colonne.
Nello stesso pannello laterale dovrebbero esserci dei comandi intuitivi per vedere le prime n righe di ciascuna tabella (dietro possono avere un select top), e una lista di query già fatte salvate dentro saved_queries.json con una descrizione per ciascuna.
In alto un editor di testo dovrebbe dare la possibilità di scrivere una query select ed eseguirla per vederne l'output.
In basso si dovrebbe vedere l'output dentro una tabella ui.

Qui si dovrebbe mantenere anche un registro di tabelle calcolate che si potrebbero volter salvare in csv dedicati, e utilizzare per altre analisi. Queste tabelle potrebbero risultare da delle query con cui vengono salvate

### plot editor

analogia con il sql editor. Anche qui si può chiamare direttamente una tabella oppure crearne una con una query salvata. Si deve poi scegliere il grafico e associare le parti del grafico a delle colonne della query.
Si devono poter salvare altri metadati (es titolo del grafico, tipo del grafico, parametri estetici come numero di bin ..) . La pagina dovrebbe poter mostrare un solo grafico alla volta. Ad ogni selezione di ciascun grafico la query sottostante andrebbe eseguita, e il grafico ridisegnato nel canvas.


### machine learning editor

Altra analogia a sql editor e plot editor. Anche qui si parte da una singola tabella che proviene da una query, e che corrisponde al dataset di train di un modello di regressione / classificazione.
Una altra query che generi una tabella con le stesse colonne può essere usata per generare la tabella sui cui fare prevsione.
Le previsioni si aggiungono come colonne della tabella su cui si fa la previsione.
Questa tabella può essere salvata fisicamente in un csv.
E si possono fare grafici su di essa dal plot editor.

Nel machine learning editor dovrebbero essere disponibili anche le metriche di validazione delle performance del modello, con train e test split, e con divisione tra task di :
- classificazione
- regressione
- time series regression
- clustering

Per la regressione povrebbero essere disponibili modelli di regressione lineare, random forest, regression trees, quantile regression, xgboost.
Per le serie storiche exponential trend smoothing, kalman filter.