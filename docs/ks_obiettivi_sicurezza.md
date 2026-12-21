# Kitchen System: obiettivi di sicurezza (difensiva)

Solo revisione, rafforzamento e verifica. Niente exploit, riproduzione di attacchi, payload o analisi offensiva. Stato del repo e modifiche proposte restano distinti: tutto qui è una proposta. Si parte SOLO da S0 (sola lettura); S1-S7 sono correzioni candidate dopo rapporto e approvazione di Serena. Base Git sconosciuta, ambigua o con modifiche non committate: blocca le SCRITTURE (branch, commit, stash, spostamenti, scarti), non la revisione in sola lettura; l'agente registra branch, HEAD e `git status`, segnala cosa è locale e continua a leggere senza cambiare nulla. Branch (es. `sec/hardening`) solo dopo OK di Serena, su base chiara. Un modulo alla volta: un prompt, test, un commit locale. Nessun push senza OK di Serena.

## Contesto
App desktop locale per un solo punto vendita, dati in CSV/JSON su disco, nessun server e nessuna rete di default. Il rischio realistico è: perdita o corruzione di dati, input malformati, file sbagliati, dati personali nei file. Priorità in questo ordine.

## Regole comuni
- Ogni modulo produce prima un breve elenco di rilievi (file, riga, perché è un rischio, gravità), poi le correzioni minime.
- Ogni correzione ha un test automatico difensivo. Niente cambi di comportamento non necessari.
- Suite completa verde prima e dopo.
- Docs normativi (`app_overview.md`, `ui_guidelines.md`, `ks_schema.dbml`) allineati solo se cambia ciò che descrivono; niente modifiche allo schema senza motivo.

## S0. Revisione difensiva di tutta la Cassa  (PRIMO PASSO, solo lettura)
Nessuna modifica. Rivedere `ks/ui/ks_cassa.py` e i moduli collegati (salvataggio ordini, buoni, ristampa, esportazioni, template scontrino) solo in ottica difensiva: validazione degli input, gestione errori, scritture su disco, percorsi, dati salvati e mostrati. Rapporto con rilievi per gravità, file e riga, correzione minima e modulo S1-S7. Niente exploit, payload o riproduzione di attacchi: i rilievi si descrivono per proprietà mancante, non per come violarle.
Le correzioni partono dopo la scelta di Serena.

## S1. Scritture sui file e integrità dei dati  (candidato, dopo S0 e approvazione)
- Scritture atomiche per CSV e JSON (file temporaneo + sostituzione), così un crash non lascia file a metà.
- Backup semplice prima di sovrascritture importanti.
- Gestione chiara di file mancanti, vuoti o corrotti all'apertura del progetto.

## S2. Validazione degli input
- Campi di testo, numeri, prezzi, quantità, date: limiti, tipi e messaggi chiari in tutti i form.
- Nomi di progetto, tabelle e file: caratteri ammessi, niente percorsi che escano dalla cartella del progetto.

## S3. Percorsi e file esterni
- Verificare che lettura e scrittura restino dentro le cartelle del progetto, tranne i percorsi scelti esplicitamente dall'utente (esportazioni, PDF, PNG).
- Controllare apertura di file esterni e template importati: formato atteso, errore chiaro se non valido.

## S4. Dati personali e log
- Verificare cosa finisce in log, messaggi d'errore ed esportazioni.
- Nessun dato inutile (nomi, note libere) nei messaggi tecnici. Elencare cosa viene salvato su disco.

## S5. Dipendenze
- Elenco dipendenze in `pyproject.toml`/`uv.lock`, versioni fissate, nessuna dipendenza inutilizzata.
- Controllo degli avvisi noti con lo strumento di audit del gestore pacchetti, riportando solo l'esito.

## S6. Modulo SQL: coordinamento con Fede (non parte dell'implementazione di Serena)
- Il modulo SQL è di Fede: qui serve solo coordinarsi. Quando entra nel branch, chiedergli di riesaminare le proprietà difensive già dichiarate: solo SELECT, tabelle core non modificabili, nessun accesso a file esterni, una sola istruzione per query.
- Verificare che i test esistenti le coprano; aggiungere test mancanti con casi normali, senza costruire tentativi di aggiramento.

## S7. Accessi per ruolo (collegato a O6)
Il launcher/selettore (O6) è una scelta di comodità, non una protezione: scegliere un modulo non deve dare né togliere accesso ai dati. Documentare chi può leggere cosa e dove stanno i dati. Decisione dopo Fede.

## Report finale per ogni modulo
Rilievi trovati, correzioni fatte, test aggiunti, rischi residui accettati.
