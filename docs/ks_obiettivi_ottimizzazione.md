# Kitchen System: obiettivi di ottimizzazione

## Stato del repo vs modifiche proposte
- Stato noto (remoto `feat/modular-v2`): commit `10caa73`, solo Fase 3. Il lavoro locale di Serena (SQL/grafici, non committato) non è verificato: lo stato reale si legge solo con `git status` sul suo PC.
- Tutto ciò che segue è una PROPOSTA, non modifiche già fatte.
- Ordine: si parte SOLO da O0 (revisione in sola lettura). O1-O6 sono correzioni candidate: partono dopo il rapporto O0 e l'approvazione di Serena.
- Base Git sconosciuta, ambigua o con modifiche non committate: blocca le SCRITTURE (branch, commit, stash, spostamenti, scarti), non la revisione in sola lettura. In quel caso l'agente registra branch, HEAD e `git status`, segnala cosa è locale e prosegue a leggere senza cambiare nulla.
- Il branch di lavoro si crea solo dopo OK di Serena, su base chiara.

Un modulo alla volta: ogni modulo = un prompt, test completi, un commit locale. Nessun push senza OK di Serena.

## Regole comuni
- Nessun cambio di comportamento visibile: se un modulo cambia qualcosa per l'utente, va scritto nel report.
- Prima di toccare codice: misura (tempo o numero di widget creati) e riportala. Dopo: stessa misura.
- Suite completa di test verde prima e dopo. Aggiungi un test per ogni modifica.
- Docs normativi allineati se cambia ciò che descrivono: `docs/app_overview.md`, `docs/ui_guidelines.md`, `docs/ks_schema.dbml` (e `docs/schema.json` rigenerato solo se la struttura DBML cambia). Nessuna modifica allo schema senza motivo.
- File di Fase 4 (SQL, grafici) fuori da questo lavoro: li segue chi ha la parte analisi.

## O0. Revisione di tutta la Cassa (best practice di programmazione)  (PRIMO PASSO, solo lettura)
Nessuna modifica. Rivedere `ks/ui/ks_cassa.py` e i moduli collegati e produrre un rapporto con rilievi ordinati per gravità e impatto:
- responsabilità e dimensione (file e funzioni troppo lunghi), duplicazioni, accoppiamento tra UI e logica, nomi, gestione errori, docstring e tipi, test mancanti;
- efficienza: ricostruzioni di widget, riletture di CSV, calcoli ripetuti;
- per ogni rilievo: file e riga, perché conta, correzione minima proposta, modulo (O1-O6 o S1-S7) in cui entrerebbe.
Le modifiche partono solo dopo che Serena ha scelto dal rapporto.

## O1. Reset della Cassa senza ricostruire i widget  (candidato, dopo O0 e approvazione)
Problema: `_rebuild_products_panel()` in `ks/ui/ks_cassa.py` distrugge e ricrea tutti gli spinbox ad ogni nuovo ordine o pulizia, perché `reload_catalog()` ricostruisce tutto.
Obiettivo:
- Nuovo ordine o svuotamento: azzerare solo le quantità (prodotti, menu, buoni usati/venduti) e aggiornare i totali.
- Ricostruire i pannelli solo quando il catalogo cambia davvero (prodotti, prezzi, categorie, menu, buoni, valuta, lingua, tema).
Verifica: due ordini di fila non portano le quantità del primo; modifica ordine esistente carica ancora le quantità giuste; cambio prezzo in Dimensioni si riflette in Cassa.

## O2. Contatori e stato che non si aggiornano
Contatori che richiedono refresh manuale: elencarli, poi aggiornarli con eventi mirati (non con ricostruzioni complete). Verifica con test dedicati.

## O3. Divisione di `ks_cassa.py` (~1000 righe)
Separare in moduli piccoli per responsabilità: pannelli (prodotti, menu, buoni), riepilogo e totali, salvataggio/ristampa. Nessuna logica nuova, solo spostamenti. I test esistenti devono passare senza modifiche.

## O4. Caricamento dati
Verificare quante volte `get_table_dicts` rilegge i CSV per una singola azione. Introdurre cache semplice con invalidazione esplicita quando si scrive. Misurare apertura Cassa e salvataggio ordine.

## O5. Avvio e schermate
Il caricamento lazy delle schermate c'è già. Controllare cosa si importa all'avvio (librerie pesanti: matplotlib, polars, xlsxwriter) e rimandarle alla prima apertura della schermata che le usa. Misurare tempo di avvio.

## O6. Selettore schermate / launcher opzionale (PROPOSTA, da valutare con Fede)
Idea di Serena: un lanciatore che permette di avere solo Cassa, solo Analisi o entrambe (es. PC della cassa con la sola Cassa).
Vincoli:
- Branch separato (es. `opt/launcher`), basso accoppiamento: il launcher resta indipendente da Cassa e Analisi, che si aprono anche senza di lui. Come lo si rimuove si decide nel design, non prima.
- Opzionale: se manca o è disattivato, l'app si avvia come oggi con Cassa e Analisi. Nessuna schermata esistente cambia.
- Il launcher sceglie solo cosa caricare o scaricare. Non è un controllo di accesso: non dà né toglie permessi sui dati (vedi S7 nel file sicurezza).
- Prima del codice: documento breve con struttura delle dipendenze per ruolo e modo di installazione. Decisione dopo la risposta di Fede e dopo O1-O5.
- Test: avvio senza launcher, con solo Cassa, con solo Analisi; entrambe le entrate funzionano.

## Fuori scopo
Nuove funzionalità, cambi allo schema dati, Fase 4, ML.
