# Kitchen System — App Overview (v2 Modulare)

> Specifica modulare completa (v2) pensata per lo sviluppo incrementale in **4 fasi (12 moduli, `M0`–`M11`)**, mantenendo l'intera visione originale e risolvendo le ambiguità tecniche.
> Schema dati di riferimento: [`ks_schema.dbml`](./ks_schema.dbml) · Linee guida UI/UX: [`ui_guidelines.md`](./ui_guidelines.md)

### Roadmap Incrementale

| Fase | Moduli | Obiettivo della milestone |
| :--- | :--- | :--- |
| **Fase 1 — Fondamenta** | `M0`, `M1`, `M2`, `M3` | Struttura app, gestione progetti & merge, datacenter Polars/CSV validato, settings & i18n |
| **Fase 2 — Core POS** | `M4` (`4a`–`4b`), `M5` (`5a`–`5c`) | Anagrafiche complete e Cassa operativa (prodotti, menu fantasma, voucher, storico prezzi) |
| **Fase 3 — Output & Utility** | `M6` (`6a`–`6b`), `M7`, `M8` (`8a`–`8b`) | Stampa scontrini/voucher + editor template, Notebook, Export Excel e Power BI |
| **Fase 4 — Statistical Package** | `M9`, `M10`, `M11` (`11a`–`11c`) | SQL Editor + pipeline tabelle derivate, Plot Editor, ML Editor opzionale |

> **Gate QA permanente**: ogni incremento completato su `feat/modular-v2` richiede test automatici verdi e verifica GUI reale su finestra Windows CustomTkinter (`VERIFICATO`) prima del commit, secondo `.agents/rules/kitchen-qa.md` e `.agents/agents/gui-tester.md`.

---

## FASE 1 — Fondamenta & Configurazione

### Modulo 0 — Visione, Principi, Stack Tecnologico & Navigazione

#### Visione e obiettivi
**Kitchen System (`ks`)** è un'applicazione desktop costruita in Python con `customtkinter` che unisce le esigenze operative di una cassa per ristorante/evento con un modello semantico robusto per l'analisi avanzata e aggiornabile dei dati di vendita.

I dati dell'app sono salvati in tabelle relazionali locali (CSV gestiti da Polars) descritte in [`ks_schema.dbml`](./ks_schema.dbml). Le tabelle fact (`invoices`, `orders_products`, `orders_menu_used`, `orders_voucher_used`, `orders_voucher_sold`) raccolgono i fatti di vendita; le tabelle dimensionali definiscono anagrafiche, regole di sconto, voucher, ricette e costi.

La struttura dati e l'applicazione devono supportare:
- **Aggiornamento diretto dalla UI** di prodotti, prezzi, categorie, menu sconto, voucher, ricette e costi, **senza generare bug né alterare i dati storici**.
- **Analisi SQL approfondita** tramite engine `polars` (`pl.SQLContext`).
- **Previsioni e modelli statistici/ML** (es. serie storiche, regressione, classificazione) su dataset generati da query.
- **Codice funzionante, minimale ma ben commentato**, sviluppato per moduli incrementali indipendenti.
- **Multilingua (`IT` / `EN`)**: tutte le etichette UI passano da un piccolo modulo di traduzione (`ks/i18n/` con l'helper `t(key)`), selezionabile già all'avvio e modificabile in seguito dalle impostazioni. A runtime le stringhe vengono dai dizionari Python incorporati in `ks/i18n/translations.py` (unica fonte, compilata nell'eseguibile); `it.json` e `en.json` restano la stessa tabella in forma leggibile e vengono confrontati dai test, come `docs/ks_schema.dbml` per lo schema.

#### Stack tecnologico e compatibilità OS
- **Dipendenze Core (obbligatorie, cross-platform)**:
  - `customtkinter` — interfaccia grafica desktop
  - `polars` — gestione tabelle CSV ed engine SQL
  - `CTkMessagebox` — dialoghi di conferma e avvisi
  - `CTkMenuBarPlus` — barra di navigazione superiore
  - `CTkColorPicker` — selezione colori categorie prodotto
  - `matplotlib` — rendering grafici (Plot Editor)
- **Dipendenze Opzionali Windows (stampa termica/PDF nativa)**:
  - `win32printing` (`win32print` / `win32ui`) — **importata in modo condizionale**: l'app deve avviarsi e funzionare regolarmente anche su macOS/Linux (o su Windows senza stampante configurata), disabilitando in modo pulito le sole azioni di stampa fisica e mostrando un avviso informativo se invocate.
- **Dipendenze Opzionali Analisi Avanzata (Fase 4)**:
  - `scikit-learn` (e altre librerie ML/TS solo se necessarie in Fase 4), caricate on-demand così da non appesantire il core POS.
- Altre librerie possono essere introdotte solo se strettamente necessarie e utili.

#### Mappa del menu di navigazione (`CTkMenuBarPlus`)
La finestra principale monta una barra superiore fissa con le seguenti voci:

| Voce Navbar | Destinazione / Sottomenu | Modulo |
| :--- | :--- | :--- |
| **Progetto** | `Apri / Cambia Progetto`, `Impostazioni Generali`, `Esci` | M1, M3 |
| **Cassa** | Schermata `Invoice Register` (schermata di default all'apertura di un progetto) | M5 |
| **Dimensioni** | Schermata `Dimension Settings` (tab Vendite + Food/Cost) | M4 |
| **Stampante** | Schermata `Printer Editor` | M6 |
| **Notebook** | Schermata `Notebook & Calcolatrice` | M7 |
| **Export** | Schermata `Export Panel` (Excel / Power BI) | M8 |
| **Analisi** | Sottomenu → `SQL Editor`, `Plot Editor`, `ML Editor` | M9, M10, M11 |

---

### Modulo 1 — Gestione Progetti & Struttura Cartelle

#### Schermata di apertura (Sessione Progetti)
All'avvio dell'applicazione si apre il pannello di gestione progetti, con un **selettore lingua (`Italiano` / `English`)** sempre accessibile in alto (applicato subito a tutta la UI e salvato in `app_config.json`) e 5 azioni:
1. **`Create new project`**: crea la cartella progetto con tutte le tabelle core vuote (solo intestazioni secondo `ks_schema.dbml`) e le configurazioni di default.
2. **`Open project`**: seleziona e apre un progetto esistente caricandone `datacenter` e `settings.json`.
3. **`Create demo project`**: crea un progetto precompilato con dati dimostrativi coerenti su tutte le 16 tabelle core:
   - **3 categorie**: `Pizza` (`#E74C3C`), `Bibite` (`#3498DB`), `Dolci` (`#F1C40F`).
   - **10 prodotti** (9 attivi + 1 disattivo `is_active = false` per testare il filtro cassa): `Margherita` (7.50), `Diavola` (9.00), `Quattro Formaggi` (9.50), `Vegetariana` (8.50), `Pizza del Mese` (11.50, disattivo), `Coca Cola 33cl` (2.50), `Acqua Naturale 50cl` (1.50), `Birra Artigianale 33cl` (4.50), `Tiramisù` (5.00), `Panna Cotta` (4.50).
   - **2 menu sconto** (con relative `menu_rules`): `Menu Pizza + Bibita` (sconto `1.50` €: 1× Margherita + 1× Coca Cola 33cl) e `Menu Completo` (sconto `3.00` €: 1× Diavola + 1× Birra Artigianale 33cl + 1× Tiramisù).
   - **1 voucher**: `Buono 5 Euro` (`custom`, `price = 5.00`, `value = 5.00`, scadenza `2027-12-31`, template `default_voucher.json`).
   - **6 ingredienti** (`Impasto`, `Pomodoro`, `Mozzarella`, `Salame Piccante`, `Mascarpone`, `Caffè`), **3 ricette** (per `Margherita`, `Diavola`, `Tiramisù` + relative `ingredients_recipes`), **2 spese** (`expenses`), **4 movimenti inventario** (`ingredients_inventory`, inclusa 1 rilevazione giacenza con `expense_id = null`).
   - **20 fatture** (`invoices`, distribuite su 3 giorni con tutti i metodi di pagamento `cash`, `card`, `voucher`, `complimentary`, `orders_products` con `unit_price` congelato, `orders_menu_used`, `orders_voucher_used`, `orders_voucher_sold` e 1 ordine staff/omaggio `order_as_voucher = true`).
   - **Conversioni UOM precaricate** in `uom_conversions` (`g↔kg`, `ml↔L`, `cl↔ml`, `cl↔L`).
4. **`Delete project`**: elimina una cartella progetto previa doppia conferma esplicita (`CTkMessagebox`).
5. **`Merge projects`**: unisce due o più progetti esistenti in un **nuovo** progetto (vedi specifica sotto).

#### Struttura delle cartelle di un progetto
Tutti i progetti risiedono dentro una cartella base `projects/` (di default nella cartella utente/Documenti o configurabile dall'utente, per evitare problemi di permessi Windows in cartelle di sistema). Ogni progetto è una cartella autonoma `projects/<nome_progetto>/`:

```text
projects/<nome_progetto>/
├── csv/                # Tabelle core dello schema (ks_schema.dbml)
├── csv_derived/        # Tabelle calcolate salvate da SQL Editor / ML Editor
├── json/               # File di configurazione e metadati
│   ├── settings.json           # Impostazioni del progetto (Modulo 3)
│   ├── schema.json             # Definizione colonne, tipi e chiavi per controlli strutturali
│   ├── receipts_templates/     # Template JSON per scontrini
│   ├── voucher_templates/      # Template JSON per voucher
│   ├── saved_queries.json      # Query SQL salvate (Modulo 9)
│   └── saved_plots.json        # Definizioni grafici salvati (Modulo 10)
├── notes/              # File .md e .txt gestiti dal Notebook (Modulo 7)
└── PowerBI/            # Report .pbip / .pbix collegati ai CSV del progetto (Modulo 8)
```

#### Specifica dettagliata di `Merge projects` (rimappatura ID interi)
Per unire `N >= 2` progetti senza rompere i tipi `int` delle chiavi né generare collisioni su merge successivi:
1. **Input**: l'utente seleziona i progetti sorgente `[P_1, P_2, ..., P_N]` e inserisce il nome del nuovo progetto `P_merged`. I progetti sorgente restano intatti (sola lettura).
2. **Tabella `projects`**: nel progetto `P_merged` viene creata una tabella aggiuntiva `projects (project_id: int [pk], project_name: text [not null])` popolata con `(1, nome_P_1), (2, nome_P_2), ...`.
3. **Colonna `project_id`**: a tutte le tabelle di `P_merged` viene aggiunta la colonna `project_id: int [not null]` (FK → `projects.project_id`) per identificare il progetto di provenienza di ogni riga.
4. **Rimappatura sequenziale delle PK e traduzione delle FK**:
   - Per ogni progetto sorgente `P_k` e per ciascuna tabella `T`, il motore mantiene una mappa `id_map[P_k][T] = {old_pk: new_pk}` assegnando nuovi ID interi consecutivi a partire da `max_id_corrente(T) + 1` (partendo da `1`).
   - Le tabelle vengono elaborate in **ordine topologico** (prima i padri, poi i figli):
     1. *Livello 1 (indipendenti)*: `categories`, `menu_discounts`, `ingredients`, `expenses`, `uom_conversions`.
     2. *Livello 2*: `products` (traduce `category_id`), `recipes` (traduce `prod_id`), `invoices` (nuovi `invoice_id`).
     3. *Livello 3*: `menu_rules` (traduce `menu_id`, `prod_id`), `voucher_types` (traduce `menu_id`, `prod_id`, `category_id` se non nulli), `ingredients_recipes` (traduce `recipe_id`, `ing_id`), `ingredients_inventory` (traduce `expense_id`, `ing_id`).
     4. *Livello 4 (fact vendite)*: `orders_products` (traduce `invoice_id`, `prod_id`), `orders_menu_used` (traduce `invoice_id`, `menu_id`), `orders_voucher_used` (traduce `invoice_id`, `voucher_id`), `orders_voucher_sold` (traduce `invoice_id`, `voucher_id`).
   - Se uno dei progetti sorgente è a sua volta risultato di un merge precedente, la sua tabella `projects` viene integrata rimappando anche i `project_id` con la stessa logica.
5. **Risultato**: tutte le PK/FK restano `int`, nessuna collisione è possibile, lo schema rimane 100% compatibile con tutte le schermate, le query SQL e Power BI, e ogni analisi può filtrare o raggruppare per `project_id`.

---

### Modulo 2 — Motore Dati & Schema (`datacenter` + `ks_schema.dbml`)

#### Architettura del layer dati
- Il database locale del progetto è l'insieme dei file CSV in `csv/` (tabelle core) e `csv_derived/` (tabelle calcolate), caricati in memoria come `polars.DataFrame` e registrati in un `pl.SQLContext`.
- **Separatore CSV**: configurabile tra `;`, `\t` (tab) e `|`, **scelto alla creazione del progetto** e salvato in `settings.json`. Tutti i CSV usano quoting standard RFC 4180 (nessuna rimozione manuale di caratteri dai campi testo).
- **Struttura core rigida + layer analitico libero**: le tabelle in `csv/` hanno struttura fissa definita da `ks_schema.dbml` e validata tramite `schema.json`. L'utente può creare liberamente nuove tabelle/colonne calcolate in `csv_derived/` tramite SQL Editor e ML Editor senza mai alterare le tabelle core.

#### Contratto del `datacenter` (regole di integrità)
Poiché i CSV non hanno vincoli nativi, `ks/datacenter` garantisce:
1. **Generazione ID**: `new_id = max(pk) + 1`, con fallback `1` se la tabella è vuota.
2. **Validazione PK / FK / `not null`**: ogni inserimento o aggiornamento valida l'esistenza delle FK referenziate e i campi obbligatori prima di scrivere.
3. **Soft-delete sulle dimensioni**: nessuna cancellazione fisica di righe referenziate da altre tabelle; si imposta `is_active = false`.
4. **Scrittura atomica**: il salvataggio di una fattura (`invoices` + `orders_products`, `orders_menu_used`, `orders_voucher_used`, `orders_voucher_sold`) avviene in modalità *all-or-nothing* (scrittura su file temporaneo + replace) e aggiorna immediatamente `pl.SQLContext`.
5. **Arrotondamento monetario**: tutti i valori monetari (`Float64`) vengono arrotondati a 2 decimali in scrittura (`round(val, 2)`).

#### Fonte di verità dello schema (DBML incorporato)
- **`ks/datacenter/ks_schema_dbml.py`** (`KS_SCHEMA_DBML`) è la fonte di verità usata a runtime: è una stringa Python, quindi finisce compilata nell'eseguibile e l'app non legge nessun file `docs/` all'avvio. Da lì `parse_dbml()` ricava tipi Polars, chiavi PK/FK, vincoli `not_null`/`unique`, enum (`payment_method`) e ordine topologico.
- **`docs/ks_schema.dbml`** è la stessa definizione in forma leggibile dall'uomo; **`docs/schema.json`** è l'artefatto machine-readable generato, utile per ispezione e per i test. Nessuno dei due serve all'app confezionata.
- Ogni volta che si modifica lo schema, aggiorna `KS_SCHEMA_DBML` e `docs/ks_schema.dbml` in modo coerente, poi rigenera e committa `docs/schema.json` con:
  ```powershell
  .venv\Scripts\python.exe -m ks.datacenter.dbml_to_schema
  ```
  *(oppure `uv run python -m ks.datacenter.dbml_to_schema`)*. `tests/test_phase1.py` confronta DBML di repo, DBML incorporato e `docs/schema.json`: se divergono, i test falliscono. Alla creazione di ogni progetto, lo schema viene copiato/adattato in `projects/<nome>/json/schema.json`.

#### Struttura delle 16 tabelle core e regole chiave
Lo schema in [`docs/ks_schema.dbml`](./ks_schema.dbml) definisce **16 tabelle core** (5 fact vendite, 10 dimensionali + 1 tabella di riferimento `uom_conversions`), con le seguenti regole vincolanti:
- **`recipes`**: relazione **1-a-1** (`prod_id int [not null, unique]`, `Ref: recipes.prod_id - products.prod_id`).
- **`voucher_types`**:
  - `value` è il valore di riscatto applicato allo sconto quando si usa il voucher (di norma `value >= price`); `price` è il prezzo di acquisto del voucher.
  - Colonna prodotto uniformata a `prod_id` con `Ref:` esplicite verso `menu_discounts.menu_id`, `products.prod_id`, `categories.cat_id` (valorizzata solo se `voucher_type` corrisponde).
- **`menu_discounts` (calcolo al volo, nessuna colonna stantia)**: salva solo `menu_id`, `menu_name`, `discount_amount` (unica fonte di verità) e `is_active`. `base_price` (`sum(menu_rules.qty * products.prod_price)`) e `final_price` (`max(0.0, base_price - discount_amount)`) **non sono salvati su CSV** ma calcolati al volo dal datacenter (`compute_menu_prices`) e mostrati in anteprima nella UI.
- **Conversioni unità di misura (`uom_conversions` + `ks/datacenter/uom.py`)**: i fattori di conversione vivono nella tabella core `uom_conversions (conv_id, from_uom, to_uom, factor)` (prepopolata alla creazione del progetto con `g↔kg`, `ml↔L`, `cl↔ml`, `cl↔L`). L'helper `convert_uom(qty, from_uom, to_uom, conversions_df)` converte qualsiasi quantità in ricette (`ingredients_recipes`) e inventario (`ingredients_inventory`) verso l'unità canonica `ingredients.uom`; la tabella è inoltre interrogabile direttamente in SQL Editor e Power BI.
- **Metodi di pagamento (`Enum payment_method`) e Tavolo (`table_id`)**:
  - `invoices.payment_method` è vincolato all'enum predefinito `payment_method` definito in un punto unico (`docs/ks_schema.dbml` → `docs/schema.json`): `cash`, `card`, `voucher`, `complimentary` (mostrati in UI tramite `ks/i18n` come `Contanti`/`Carta`/`Voucher`/`Omaggio` o `Cash`/`Card`/`Voucher`/`Complimentary`).
  - `invoices.table_id` è un campo opzionale (`text`): in UI è una combobox editabile con preset rapidi (`01`..`50`) o testo libero (es. `"Bancone"`, `"Asporto"`).
- **`ingredients_inventory`**: `expense_id` è **nullable** per supportare sia carichi da acquisto (legati a `expenses`) sia rilevazioni di giacenza/rettifiche di magazzino senza spesa.
- **Vincoli `[not null]` e unicità**: `orders_products.unit_price`, `orders_menu_used.unit_discount`, `orders_voucher_used.voucher_value`, `orders_voucher_sold.qty`, `orders_voucher_sold.unit_price`, `invoices.ts_date`, `invoices.ts_time`, `invoices.payment_method`, `categories.cat_name`, `menu_rules.qty`, `expenses.expense_amount`; unicità su `menu_rules(menu_id, prod_id)`, `ingredients_recipes(recipe_id, ing_id)` e `uom_conversions(from_uom, to_uom)`.

---

### Modulo 3 — General Settings (`settings.json`)

#### Separazione tra configurazione progetto e configurazione app
- **`projects/<nome>/json/settings.json`** (impostazioni specifiche del progetto aperto, modificabili dalla schermata `General Settings`):

| Chiave | Tipo | Default | Descrizione |
| :--- | :--- | :--- | :--- |
| `printer_name` | `str \| null` | `null` | Nome stampante Windows collegata (`null` = nessuna stampa) |
| `receipt_copies` | `int` | `1` | Numero di copie stampate per ogni scontrino (`>= 1`) |
| `receipt_template` | `str` | `"default_receipt.json"` | Template JSON attivo per gli scontrini in `json/receipts_templates/` |
| `currency` | `str` | `"€"` | Simbolo valuta mostrato accanto a prezzi e importi (`€`, `$`, `£`, …) |
| `csv_separator` | `str` | `";"` | Separatore dei CSV del progetto (`;`, `\t`, `\|`), fissato alla creazione |
| `appearance_mode` | `str` | `"dark"` | Tema chiaro/scuro (`"dark"` \| `"light"`) |
| `color_theme` | `str` | `"blue"` | Tema colori CustomTkinter (`"blue"`, `"dark-blue"`, `"green"`) |

- **`app_config.json`** (file minimo globale dell'app, fuori dai singoli progetti): salva `language` (`"it"` | `"en"`, default `"it"`, selezionabile già nella schermata iniziale e modificabile anche da `General Settings`), `projects_base_dir` (percorso della cartella `projects/`) e `last_opened_project` per agevolare l'apertura rapida.

---

## FASE 2 — Operatività Cassa (Core POS)

### Modulo 4 — Dimension Settings (Anagrafiche)

Schermata a schede separate per la gestione delle tabelle dimensionali. Regole comuni a tutte le sottoschede:
- Ogni record ha un flag **`is_active`** (`bool`) che controlla se l'elemento è visibile e utilizzabile in cassa (`Invoice Register`) e nei dropdown operativi.
- **Soft-delete**: un elemento già referenziato da ordini/fatture non può essere eliminato fisicamente; l'utente lo disattiva (`is_active = false`).
- **Aggiornamento live**: salvare una sottoscheda aggiorna immediatamente `datacenter` e notifica la Cassa per ricaricare i controlli (senza alterare fatture già salvate).

Per uno sviluppo incrementale, il modulo è diviso in due sottomoduli:

#### Sottomodulo 4a — Dimensioni Vendite (prerequisito diretto per la Cassa)
1. **`categories`**: `cat_name`, `color` (selezionato tramite `CTkColorPicker`), `is_active`.
2. **`products`**: `prod_name`, `prod_price` (`>= 0`), `category_id` (dropdown categorie attive), `is_active`. *(Campi extra come `description` non inclusi in questa versione.)*
3. **`menu`**: gestisce `menu_discounts` (`menu_name`, `discount_amount >= 0`, `is_active`, con anteprima di `base_price` e `final_price` calcolati) e le relative **`menu_rules`** (lista di `(prod_id, qty >= 1)` senza prodotti duplicati nello stesso menu, che definisce i prodotti congiuntamente richiesti per attivare lo sconto).
4. **`voucher`**: gestisce `voucher_types` (`voucher_name`, `voucher_type` tra `product`, `menu`, `category`, `custom`; FK condizionale `prod_id` / `menu_id` / `category_id`; `price >= 0`; `value >= 0`; `expiration_date` opzionale; `description`; `printer_template`; `is_active`).

#### Sottomodulo 4b — Food & Cost Management
5. **`ingredients`**: `ing_name`, `uom`, `unit_price`, `package_price`, `package_units`, `is_active`. *(Campi extra come `unit_kcal` non inclusi in questa versione.)*
6. **`recipes`**: **1 ricetta per prodotto** (`recipes.prod_id` univoco, `prod_qty`, `is_active`), collegata a `ingredients_recipes` dove ogni riga specifica `(ing_id, ing_qty, ing_uom)` convertita all'unità canonica `ingredients.uom` tramite `uom_conversions`.
7. **`expenses` & `ingredients_inventory`**: registrazione delle spese (`expense_date`, `expense_amount`, `owner`, `description`) e dei movimenti/rilevazioni inventario ingredienti (`ing_id`, `ing_qty`, `expense_id` opzionale, `measurement_record_date`, `measurement_record_time`, `is_active`).

---

### Modulo 5 — Invoice Register (Cassa)

Interfaccia operativa principale, strutturata in 3 pannelli (`invoice metadata`, `record type`, `main canvas`) e sviluppabile in 3 incrementi (`5a`, `5b`, `5c`). *(Funzionalità extra come `RemainderBox` e `delivery_service` sono escluse da questa versione della specifica.)*

#### Formule e invarianti contabili
Tutti i calcoli del pannello seguono queste regole rigide:
- `base_price = sum(orders_products.qty * unit_price) + sum(orders_voucher_sold.qty * unit_price)`
- `menu_discounts_tot = sum(orders_menu_used.qty * unit_discount)`
- `voucher_discounts_tot = sum(orders_voucher_used.qty * voucher_value)`
- **Caso normale (`order_as_voucher = False`)**:
  - `total_discounts = menu_discounts_tot + special_discount + voucher_discounts_tot`
  - `final_price = max(0.0, round(base_price - total_discounts, 2))`
- **Caso omaggio / staff (`order_as_voucher = True`)**:
  - Serve per ordini staff/omaggio che azzerano l'incasso mantenendo però il tracciamento completo dei prodotti erogati in `orders_products`.
  - `total_discounts = base_price`
  - `final_price = 0.00`
  - In `invoices` viene salvato `order_as_voucher = true`.

#### Politica di storicizzazione prezzi (`new` vs `update`)
- Modificare il prezzo di un prodotto in `Dimension Settings` ha effetto **solo sulle fatture future** e non modifica mai le fatture passate (che conservano lo snapshot `orders_products.unit_price`).
- In modalità **`update invoice`**:
  - I prodotti già presenti nella fattura caricata **mantengono il loro `unit_price` storico** (anche se il listino nel frattempo è cambiato, e vengono mostrati comunque nella UI anche se il prodotto nel frattempo ha `is_active = false`).
  - Eventuali *nuovi* prodotti aggiunti alla fattura durante l'update usano il prezzo di listino corrente.

#### Sottomodulo 5a — Order Products, Invoice Metadata & Record Type
- **`order products`** (primo pannello del `main canvas`): un box/frame per ogni categoria attiva (`categories`), contenente uno spinbox per ciascun prodotto attivo (`products.is_active = true`) della categoria.
- **`invoice metadata`** (pannello laterale corrispondente a una riga di `invoices`):
  - *Label automatiche*: `invoice_id`, `n of products` (somma quantità in `order products`), `base_price`, `total_discounts`, `final_price`, `date` (editabile, default data odierna).
  - *Input manuali*: checkbox `all orders as voucher` (ordini staff/omaggio), `customer_name`, `table_id`, `payment_method`, `special_discount` (`>= 0`), `notes`.
  - *Pulsanti*:
    - **`Clear`**: resetta i widget di input senza toccare i dati su disco.
    - **`Confirm`**: valida l'ordine, salva atomicamente su `invoices` e su tutte le tabelle `orders_*` coinvolte (append in `new invoice`, sostituzione righe dell'invoice in `update invoice`), avvia la stampa se configurata (Modulo 6), e poi esegue `Clear` aggiornando `invoice_id`.
- **`record type`** (barra inferiore):
  - Dropdown tra **`new invoice`** (assegna automaticamente `max(invoice_id) + 1`) e **`update invoice`** (permette di selezionare un `invoice_id` esistente e caricare tutti i suoi dati nei pannelli).
  - Pulsante **`delete last invoice`**: apre un alert di conferma (`"Confirm you want to delete invoice with invoice_id X and with N products? OK | Cancel"`) e, se confermato, esegue il **cascade delete** dell'ultima fattura da `invoices` e da tutte le 4 tabelle figlie (`orders_products`, `orders_menu_used`, `orders_voucher_used`, `orders_voucher_sold`).

#### Sottomodulo 5b — Pannello Menu & Algoritmo "Ordine Fantasma"
- Secondo pannello del `main canvas`: uno spinbox per ogni menu attivo in `menu_discounts`.
- **Autofill (attivo di default)**: calcola automaticamente i menu applicabili a partire dalle quantità in `order products` usando un dizionario "ordine fantasma" `{prod_id: qty_residua}`:
  1. I menu attivi vengono ordinati in modo deterministico per **`discount_amount` decrescente** (a parità, per somma delle quantità richieste decrescente, poi `menu_id` crescente).
  2. Finché esiste almeno un menu le cui `menu_rules` sono tutte soddisfatte dalle quantità residue, si incrementa il contatore di quel menu di `1` e si sottraggono le relative quantità dal dizionario fantasma.
  3. Ogni modifica in `order products` ricalcola l'autofill.
- **Modalità manuale**: un toggle permette all'utente di disabilitare l'autofill e impostare liberamente i contatori dei menu (es. `5` menu da `2€` → `10€` aggiunti a `total_discounts`).

#### Sottomodulo 5c — Pannello Voucher (`use voucher` & `buy voucher`)
Terzo pannello del `main canvas`, diviso in due sottopannelli che condividono la lista dei `voucher_types` attivi (non scaduti rispetto a `expiration_date` se valorizzata):
- **`use voucher`** (riscatto voucher — impatta `total_discounts` sommando `voucher_types.value`):
  - `product voucher`: selezionabile solo se in `order products` la quantità del prodotto associato è `>= qty_voucher`.
  - `menu voucher`: selezionabile solo se nel pannello `menu` la quantità del menu associato è `>= qty_voucher`.
  - `category voucher`: selezionabile solo se la somma delle quantità dei prodotti di quella categoria in `order products` è `>= qty_voucher`.
  - `custom / fixed import`: selezionabile in quantità arbitraria.
  - Non genera stampa di template voucher.
- **`buy voucher`** (vendita/emissione voucher — impatta `base_price` sommando `voucher_types.price`):
  - Tutti i voucher attivi in `voucher_types` sono selezionabili in quantità arbitraria.
  - Alla conferma dell'ordine, per ogni unità di voucher acquistato viene stampato il template corrispondente (`voucher_types.printer_template`, Modulo 6), oltre allo scontrino dell'ordine.

---

## FASE 3 — Output, Stampa e Utility

### Modulo 6 — Motore di Stampa & Printer Editor

Gestisce la definizione e la stampa di scontrini e voucher tramite file JSON strutturati, usando `win32print` e `win32ui` su Windows (come negli esempi `printerFormat.json` e `printer_function_example.py`) con import condizionale per restare compatibile con altri OS.

#### Sottomodulo 6a — Motore di Stampa (`Printer Engine`)
- **Regola di sicurezza**: al click su `Confirm` in Cassa, l'ordine viene **sempre salvato prima sui CSV** e solo dopo si avvia la stampa. Errori di stampa (stampante spenta, non trovata, file PDF aperto in `Microsoft Print to PDF`) mostrano un avviso (`CTkMessagebox`) senza perdere i dati dell'ordine.
- **Comportamento alla conferma**:
  - Se `printer_name` è `null` o l'OS non supporta `win32printing`, la stampa viene saltata silenziosamente (o con avviso se richiesta manualmente).
  - Su **`Nuovo ordine`**, stampa `receipt_copies` copie dello scontrino usando il template attivo configurato in `settings.json` (`receipt_template`, default `"default_receipt.json"`; se mancante o illeggibile, mostra un avviso e usa `default_receipt.json` se disponibile senza perdere l'ordine), più **1 stampa per ogni unità di voucher acquistato** (`orders_voucher_sold` / `buy voucher`) usando il relativo `voucher_types.printer_template` (mai per i voucher usati).
  - Su **`Modifica ordine`** (`AGGIORNA ORDINE`), **non** ristampa automaticamente scontrini o voucher già emessi; l'utente può usare il pulsante dedicato **`Ristampa scontrino`** per ristampare il solo scontrino dell'ordine caricato senza risalvarlo né riemettere voucher.

#### Sottomodulo 6b — Printer Editor UI
- Interfaccia per creare, modificare e riordinare i blocchi dei template JSON salvati in `json/receipts_templates/` e `json/voucher_templates/`, più un pulsante **`Stampa di prova`** (utilizzabile con `Microsoft Print to PDF` per anteprima).
- **Contratto `boxType` supportati**:
  - *Esistenti (da `printerFormat.json`)*: `textBox`, `draw_with_text_ASCII`, `order id`, `prodBox`, `total price`, `total discount`, `noteBox`, `timestamp`.
  - *Aggiunti*: `base price`, `customer_name`, `table_id`, `payment_method`, `menuBox` (dettaglio menu applicati), `voucherBox` (dettaglio voucher usati/acquistati).

---

### Modulo 7 — Notebook & Calcolatrice

Editor di testo integrato per i file `.md` (testo semplice, senza rendering markdown in CustomTkinter) e `.txt` contenuti in `projects/<nome>/notes/`.

- **Gestione file**:
  - Lista file `.txt` e `.md` nella cartella `notes/` del progetto attivo.
  - Operazioni: **crea**, **apri**, **salva**, **rinomina** (con controllo anti-sovrascrittura di file esistenti), **elimina** (con popup di conferma `CTkMessagebox`).
- **Calcolatrice integrata**:
  - Pannello comprimibile (toggle mostra/nascondi) con campo di testo per espressioni aritmetiche lunghe, valutate in sicurezza tramite parser `ast` (mai `eval`).
  - Pulsante **`Use in notes`** che inserisce espressione e risultato direttamente nel testo della nota corrente.

---

### Modulo 8 — Export Panel (Excel & Power BI `.pbip`)

Pannello dedicato all'esportazione dei dati del progetto verso strumenti esterni, suddiviso in due funzionalità:

#### Sottomodulo 8a — Export Excel
- Checklist di tutte le tabelle disponibili nel progetto (sia core da `csv/` che derivate da `csv_derived/`), con opzione *seleziona tutte / singole*.
- Esportazione in un unico file `.xlsx` (un foglio per tabella) tramite Polars (`write_excel` / `xlsxwriter`) nel percorso scelto dall'utente.

#### Sottomodulo 8b — Export Power BI (`.pbip`)
- Genera un report vendite `.pbip` nella cartella `projects/<nome>/PowerBI/`, con modello semantico e relazioni basati su `docs/schema.json`.
- Il modello importa le tabelle core dai CSV del progetto attivo, rispettando il separatore configurato; il report include fatturato totale, numero ordini, scontrino medio, andamento giornaliero e valore articoli per prodotto.
- Ogni export crea una nuova cartella report (con suffisso progressivo se necessario), senza sovrascrivere report esistenti. Aprire il file `.pbip` con Power BI Desktop per caricare/aggiornare i dati.

---

## FASE 4 — Pacchetto Statistico & Analisi Avanzata

### Modulo 9 — SQL Editor & Tabelle Calcolate

Ambiente SQL locale basato su `polars.SQLContext` (sintassi Polars SQL, es. `LIMIT n`).

- **Sicurezza (sola lettura sul core)**: l'editor consente solo query `SELECT`; le tabelle core in `csv/` non possono mai essere modificate o cancellate dall'SQL Editor.
- **Layout UI**:
  - *Pannello laterale*: lista tabelle core (`csv/`) e derivate (`csv_derived/`). Cliccando su una tabella mostra nomi colonne e tipi Polars; comando rapido di anteprima prime `n` righe (`SELECT * FROM <table> LIMIT n`); lista delle query salvate in `json/saved_queries.json` (nome, testo SQL, eventuale CSV derivato associato, descrizione).
  - *Area superiore*: editor di testo SQL + pulsanti `Esegui`, `Salva query`, `Salva risultato come tabella CSV`.
  - *Area inferiore*: tabella UI di output con limite/paginazione righe visualizzate (es. max 500 righe a schermo per mantenere la UI reattiva).
- **Tabelle calcolate e catene di query**:
  - Salvare una query come tabella derivata scrive `csv_derived/<nome>.csv` e registra immediatamente la tabella nel `pl.SQLContext`.
  - Una query successiva può referenziare una tabella derivata creata in precedenza, permettendo **catene/pipeline di step SQL** una sopra l'altra.
  - Pulsante **`Rigenera tutte le tabelle calcolate`**: riesegue le query salvate associate a CSV in ordine di dipendenza (o creazione) per aggiornare tutte le viste derivate dopo nuove vendite.

---

### Modulo 10 — Plot Editor

Interfaccia di visualizzazione dati basata su `matplotlib`, in stretta analogia con il SQL Editor.

- **Sorgente dati**: selezione diretta di una tabella (`csv/` o `csv_derived/`) oppure di una query salvata da `saved_queries.json`.
- **Tipi di grafico supportati**: `pie`, `line`, `barplot`, `hist`, `boxplot`.
- **Configurazione e salvataggio (`json/saved_plots.json`)**:
  - Ogni grafico salvato registra: nome plot, tipo grafico, sorgente (tabella o query), associazione colonne alle parti del grafico (`x`, `y`, `labels`/`values`, `group`), titolo e parametri estetici, eventuali **parametri dinamici chiesti all'utente** a runtime (es. `number of bins` per `hist`).
- **Rendering ed export**:
  - La pagina mostra un solo grafico alla volta nel canvas `matplotlib`.
  - Ad ogni selezione di un grafico salvato, la query/tabella sottostante viene rieseguita e il grafico ridisegnato sui dati aggiornati.
  - Pulsante **`Salva grafico come PNG`** per esportare l'immagine corrente.

---

### Modulo 11 — Machine Learning Editor *(estensione opzionale)*

Modulo caricato solo se le dipendenze ML/TS opzionali sono installate, costruito in analogia con SQL Editor e Plot Editor.

- **Flusso dati**:
  - L'utente seleziona una **query di train** (dataset di addestramento) e una **query di predict** (dataset con le stesse colonne feature su cui generare previsioni).
  - Le previsioni vengono aggiunte come nuove colonne alla tabella di predict; la tabella risultante può essere salvata in `csv_derived/` e subito visualizzata nel **Plot Editor**.
- **Preprocessing e validazione**:
  - Pipeline automatica minima per gestire valori `null` e colonne categoriche (`Pipeline` / `ColumnTransformer`).
  - Validazione con train/test split (**casuale** per dati tabellari, **cronologico** per serie storiche) e visualizzazione metriche di performance per task (`MAE`, `RMSE`, `R²` per regressione; `Accuracy`, `F1` per classificazione; `Silhouette` per clustering).
- **Sviluppo incrementale e modelli supportati**:
  - **Sottomodulo 11a — Regressione & Classificazione** (`scikit-learn`): regressione lineare, random forest, regression trees, quantile regression + modelli di classificazione.
  - **Sottomodulo 11b — Clustering** (`scikit-learn`): clustering sui dataset generati da query.
  - **Sottomodulo 11c — Time Series & Boosting**: `xgboost`, `exponential trend smoothing`, `kalman filter` (con split cronologico).
