# Kitchen System — Linee Guida UI / UX

> Questo documento definisce le **regole di design, usabilità e layout** per rendere Kitchen System semplice e intuitivo anche per utenti non esperti (es. volontari o personale in cassa sotto pressione).
> Per le convenzioni tecniche di codice CustomTkinter (`grid`, `build_*`, accesso via `datacenter`) restano valide [`.github/instructions/ui.instructions.md`](../.github/instructions/ui.instructions.md) e [`.github/skills/ctk-ui/SKILL.md`](../.github/skills/ctk-ui/SKILL.md).

---

## 1. Principi Guida (User-First)

1. **Una schermata = un compito chiaro**
   - Ogni schermata ha uno scopo evidente a colpo d'occhio.
   - Le funzioni di uso frequente (Cassa, Notebook) sono subito raggiungibili; quelle di configurazione o analisi avanzata (SQL, Plot, ML) vivono in sezioni separate così non intimidiscono chi usa solo la cassa.
2. **Linguaggio umano e multilingua coerente (`IT` / `EN`)**
   - L'utente può scegliere la lingua (**Italiano** o **Inglese**) già nella **schermata di avvio** (prima di aprire un progetto) e cambiarla in qualsiasi momento da `Impostazioni Generali` (`app_config.json`).
   - Nessuna stringa visibile deve essere scritta a mano mescolando le lingue: tutti i testi passano da un dizionario leggero (`ks/i18n/translations.py`, con `it.json` / `en.json` come specchietti in repo) tramite helper `t("chiave")`.
   - Non mostrare mai nomi di colonne DB o gergo tecnico all'utente:
     - Usa *"Ordine #014"* / *"Order #014"* invece di `invoice_id`
     - Usa *"Subtotale"* / *"Sconti"* / *"Totale da pagare"* (o *"Subtotal"* / *"Discounts"* / *"Total due"*) invece di `base_price` / `tot_discounts` / `final_price`
     - Usa *"Attivo in cassa"* / *"Active in POS"* invece di `is_active`
     - Usa *"Ordine staff / Omaggio"* / *"Staff / Complimentary"* invece di `all orders as voucher`
3. **Prevenire gli errori prima che succedano**
   - **Disabilitare** i pulsanti quando un'azione non ha senso (es. `Conferma ordine` disabilitato se non c'è nessun prodotto o voucher selezionato).
   - **Separare fisicamente** i pulsanti di conferma da quelli di reset/eliminazione, così non si cliccano per sbaglio.
   - **Conferma obbligatoria** (`CTkMessagebox`) per ogni azione irreversibile: elimina progetto, elimina ultimo ordine, elimina nota, o chiusura/cambio schermata con modifiche non salvate.
4. **Feedback immediato ma non invasivo**
   - Per azioni riuscite (es. *"Ordine #014 salvato"*, *"Prodotti salvati"*): mostrare una breve **barra/etichetta di stato** che si aggiorna in basso, **senza** popup bloccanti da dover chiudere ogni volta.
   - Usare `CTkMessagebox` solo per **errori bloccanti** o **richieste di conferma**.
5. **Stati vuoti guidati (Empty States)**
   - Mai lasciare pannelli vuoti e muti: se un progetto nuovo non ha prodotti, in Cassa mostrare un messaggio centrato *"Nessun prodotto presente. Aggiungili da Dimensioni → Prodotti."* (e lo stesso per menu, voucher, note, query salvate).

---

## 2. Finestra, Spaziature e Tipografia

- **Finestra principale**:
  - Dimensione di avvio consigliata: **`1200x750`** (o massimizzata su schermi piccoli), con `minsize(960, 620)` per evitare che i pannelli si schiaccino.
  - Layout sempre responsive con `grid` (`weight=1` sui contenitori espandibili, mai dimensioni fisse che tagliano il testo).
- **Spaziature uniformi**:
  - Margini esterni delle schermate: `padx=12, pady=12`
  - Distanza tra card/sezioni: `padx=10, pady=8`
  - Distanza tra controlli in un form: `padx=6, pady=4`
  - Angoli arrotondati coerenti su frame e pulsanti (`corner_radius=8`).
- **Gerarchia tipografica (4 livelli fissi)**:
  - **Titolo schermata**: `18px bold`
  - **Titolo sezione / categoria**: `14px bold`
  - **Testo normale / input / pulsanti**: `13px regular` (pulsanti principali `13px bold`)
  - **Etichette secondarie / aiuti / stato**: `11px` colore attenuato
  - **Totale da pagare in Cassa**: `18–20px bold` ben staccato dal resto.
- **Dimensione cliccabile**: pulsanti operativi frequenti (es. `+` / `-` in cassa, `Conferma ordine`) con altezza minima **`34–40px`**, comodi da cliccare velocemente anche in condizioni di stress.

---

## 3. Colori e Semantica Visiva (Dark & Light Mode)

- **Sempre compatibili con Dark e Light mode**: usare tuple `(colore_chiaro, colore_scuro)` di CustomTkinter per sfondi, bordi e testi secondari; evitare colori fissi che diventano illeggibili cambiando tema.
- **Semantica fissa dei pulsanti in tutta l'app**:

| Ruolo del pulsante | Stile consigliato | Esempi |
| :--- | :--- | :--- |
| **Azione primaria / Conferma** | Verde pieno (`#2E7D32`, hover `#1B5E20`) o colore tema | `Conferma ordine`, `Salva`, `Apri progetto` |
| **Azione secondaria / Neutra** | Grigio neutro o trasparente con bordo | `Pulisci`, `Annulla`, `Ristampa`, `Aggiorna` |
| **Azione distruttiva** | Rosso pieno (`#C62828`, hover `#8E0000`) | `Elimina ultimo ordine`, `Elimina progetto`, `Elimina file` |
| **Stato disabilitato / inattivo** | Testo attenuato + badge grigio | Record con `is_active = false` |

- **Colori delle categorie in Cassa**: usarli come **accento visivo** (es. fascia superiore del box categoria o bordo colorato), mantenendo sempre testo ad alto contrasto sul contenuto per garantire leggibilità.

---

## 4. Layout di Riferimento per le Schermate Principali

### 4.1 Schermata Progetti (Avvio — Modulo 1)
- Layout centrato pulito a 2 colonne, con selettore lingua `IT / EN` in alto a destra:
  - **Sinistra**: lista dei progetti esistenti (ricercabile).
  - **Destra**: pulsante grande **`Apri progetto`** + **`Nuovo progetto`** + **`Crea progetto Demo`**; in basso, separate da una linea, le azioni avanzate/distruttive **`Unisci progetti`** ed **`Elimina progetto`**.

### 4.2 Cassa / Invoice Register (Modulo 5)
Layout ottimizzato per velocità e zero errori:

```text
┌───────────────────────────────────────────────────┬──────────────────────────┐
│ [ Prodotti ]  [ Menu (2) ]  [ Voucher ]           │  RIEPILOGO ORDINE #014   │
│                                                   │  Articoli: 4             │
│ ┌─ Pizza ────────────┐  ┌─ Bibite ─────────────┐ │  Subtotale:     24,00 €  │
│ │ Margherita 7.5€ -0+│  │ Coca Cola  2.5€  -0+ │ │  Sconti:        -2,00 €  │
│ │ Diavola    9.0€ -0+│  │ Acqua      1.5€  -0+ │ │  ──────────────────────  │
│ └────────────────────┘  └──────────────────────┘ │  TOTALE:        22,00 €  │
│                                                   │                          │
│ ┌─ Dolci ────────────┐                            │  Cliente:   [          ] │
│ │ Tiramisù   5.0€ -0+│                            │  Tavolo:    [ 01     ▼ ] │
│ └────────────────────┘                            │  Pagamento: [ Contanti▼] │
│                                                   │  Sconto extra: [ 0.00  ] │
│                                                   │  [ ] Ordine staff/omaggio│
│                                                   │  Data:      [10-12-2026] │
│                                                   │  Note:      [          ] │
│                                                   │                          │
│                                                   │  [  CONFERMA ORDINE   ]  │
│                                                   │  [ Pulisci ]             │
├───────────────────────────────────────────────────┴──────────────────────────┤
│ Modalità: [ Nuovo ordine ▼ ]  (se Modifica: [ Cerca ID ▼ ] [ Carica ] [Ristampa])  [ Elimina ultimo ordine ] │
└──────────────────────────────────────────────────────────────────────────────┘
```

- **Badge sui tab**: mostrare un contatore sui tab `Menu` e `Voucher` quando sono attivi sconti o voucher (es. `Menu (2)`), così il cassiere non dimentica mai sconti applicati in un altro tab.
- **Dropdown Pagamento e Tavolo (allineati a `ks_schema.dbml`)**:
  - **Pagamento**: dropdown `readonly` popolato dall'enum unico `payment_method` in `docs/schema.json` (`cash`, `card`, `voucher`, `complimentary`), mostrato nella lingua attiva (`Contanti`, `Carta`, `Voucher`, `Omaggio` / `Cash`, `Card`, `Voucher`, `Complimentary`).
  - **Tavolo**: combobox **editabile** (opzionale) con preset rapidi (`01`..`50`) ma aperta anche a testo libero (es. `"Bancone"`, `"Asporto"`).
- **Evidenziazione visiva**: quando `Ordine staff / Omaggio` è attivo, evidenziare chiaramente `TOTALE: 0,00 € (OMAGGIO)` così non ci sono dubbi.

### 4.3 Dimension Settings (Modulo 4)
- Tab superiori chiari e raggruppati per ambito: `Categorie` | `Prodotti` | `Menu` | `Voucher` | `Ingredienti` | `Ricette` | `Spese & Inventario`.
- Ogni tab segue lo **stesso identico schema** (così chi ne impara uno li sa usare tutti):
  1. **Barra superiore**: `[ + Aggiungi ... ]`, casella di ricerca rapida (utile quando i prodotti diventano tanti), checkbox `[ ] Mostra disattivati`.
  2. **Area centrale scorrevole**: righe pulite con etichette di colonna allineate in alto (intestazione fissa, non ripetuta su ogni singola riga!).
  3. **Barra inferiore**: indicatore *"Modifiche non salvate"* (visibile solo se ci sono cambiamenti) + `[ Ripristina ]` + `[ Salva modifiche ]`.

### 4.4 Schermate Utility & Analisi (Moduli 6, 7, 8, 9, 10, 11)
- **Notebook (M7)**, **Printer Editor (M6)**, **SQL / Plot / ML Editor (M9–M11)** seguono tutti lo stesso layout a **2 zone**:
  - **Pannello laterale sinistro** (~25–30%): elenco elementi salvati (note, template, tabelle/query, grafici) con azioni rapide (`Nuovo`, `Rinomina`, `Elimina`).
  - **Area principale destra** (~70–75%): editor/configurazione in alto e anteprima/risultato in basso.
- **Testi guida brevi**: nei moduli più tecnici (Printer, Export, SQL, Plot, ML) includere una riga di spiegazione discreta sotto al titolo e placeholder concreti nei campi di input.

---

## 5. Checklist Rapida di Qualità UI (per ogni nuovo modulo)

Prima di considerare finito un modulo UI, verificare:
- [ ] Tutti i testi passano da `t("...")` (`translations.py`, specchiato in `it.json` / `en.json`), senza stringhe hardcoded miste né nomi tecnici di database.
- [ ] La schermata si adatta bene sia a `960x620` che a schermo intero (nessun testo o pulsante tagliato).
- [ ] È leggibile sia in **Dark mode** che in **Light mode**.
- [ ] Ogni pulsante distruttivo è rosso e chiede conferma.
- [ ] Ogni salvataggio/azione dà un feedback chiaro nella barra di stato.
- [ ] Lo stato vuoto (nessun dato) mostra un messaggio chiaro che guida l'utente.
- [ ] Le regole tecniche in `ctk-ui/SKILL.md` (`grid`, `build_*`, accesso solo via `datacenter`) sono rispettate.
- [ ] La schermata ha superato la verifica GUI reale Windows secondo il processo QA permanente (`.agents/rules/kitchen-qa.md` e `.agents/agents/gui-tester.md`).
