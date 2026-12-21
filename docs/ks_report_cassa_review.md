# Kitchen System — Report modifiche Cassa & Dimensioni (`opt/cassa-review`)

- **Branch**: `opt/cassa-review` (base `10caa73`, commit precedente `bbff3dd`)
- **Suite automatica**: `uv run --link-mode=copy python -m unittest discover -s tests -v` — **51/51 `OK`**

---

## 1. Sicurezza e integrità dei dati

### S1a — Eliminazione ultimo ordine (`delete_last_invoice`)
- **`ks/datacenter/ks_datacenter.py`**: in `delete_last_invoice()`, prima di scrivere su disco vengono preparati lo snapshot originale (`backup`) e i DataFrame filtrati (`updated`) per tutte e 5 le tabelle (`orders_products`, `orders_menu_used`, `orders_voucher_used`, `orders_voucher_sold`, `invoices`). Se una scrittura fallisce, ripristina lo stato in memoria (`self.database` e `update_sql_context()`), tenta il ripristino su disco di tutti i CSV già toccati (incluso il file della scrittura fallita) e, se il ripristino non riesce del tutto, solleva `RuntimeError` elencando i file CSV incerti. *(Rollback best-effort su errori di scrittura/I/O; non garantisce recupero da crash o spegnimento improvviso.)*
- **`ks/ui/ks_cassa.py`**: `on_delete_last_click()` intercetta le eccezioni di `delete_last_invoice()`, mostra `CTkMessagebox` di errore e non pulisce il form né imposta lo stato di successo.
- **Test automatici**: `tests/test_phase1.py` (`test_delete_last_invoice_rollback_on_mid_write_error`, `test_delete_last_invoice_reports_uncertain_files_on_restore_failure`), `tests/test_phase2_ui.py` (`test_delete_last_invoice_failure_does_not_show_success`).

### S1b — Scritture sicure JSON e protezione `settings.json` illeggibile
- **`ks/datacenter/ks_general_settings.py`**:
  - Aggiunto `_write_json_safe(path, payload)` che scrive su file temporaneo nella stessa cartella (`tempfile.mkstemp`), chiude il descrittore ed esegue `os.replace` solo a scrittura riuscita; in caso di errore lascia intatto il file originale, rimuove solo il temporaneo e rilancia l'eccezione.
  - `ProjectSettings.save()` usa `_write_json_safe`.
  - Introdotta `UnreadableSettingsError(ValueError)`: `ProjectSettings.load()` la solleva se `settings.json` esiste ma è illeggibile o non è un oggetto JSON valido, senza sovrascriverlo con i default; invariata la creazione dei default quando il file manca.
- **`ks/datacenter/printer_engine.py`**: `ensure_default_templates()` e `save_template()` usano `_write_json_safe` lasciando invariati formato, gestione dei file mancanti e comportamento dei template.
- **`ks_main.py`**: `App.open_project()` verifica `ProjectSettings(path)` prima di alterare `active_project_dir`, `project_settings`, `dc`, `app_config` o il workspace; intercetta solo `UnreadableSettingsError`, mostra `"Impossibile aprire il progetto: il file delle impostazioni non è leggibile. Il file non è stato modificato."` in `CTkMessagebox` e lascia intatti file e progetto già aperto.
- **Test automatici**: `tests/test_phase1.py` (`test_s1b_settings_safe_write_and_unreadable_preserved`), `tests/test_phase2_ui.py` (`test_s1b_open_project_unreadable_settings_preserves_active_project_and_file`), `tests/test_phase3.py` (esteso `test_template_validation_unreadable_and_path_traversal`).

### S2a — Validazione sconto extra in Cassa
- **`ks/ui/ks_cassa.py`**:
  - `_parse_special_discount()` è la regola condivisa tra anteprima (`update_totals_ui`) e conferma (`on_confirm_click`): accetta solo importi finiti `>= 0.0` (preservando campo vuoto -> `0.0` e formati `.` / `,`).
  - Su input invalido (`abc`, `-1`, `nan`, `inf`), l'avviso viene mostrato in rosso direttamente nella riga **Sconti** del riepilogo, il totale mostra `--`, e `Conferma ordine` viene disabilitato senza salvare nulla.
- **Test automatici**: `tests/test_phase2_ui.py` (`test_s2a_special_discount_validation`).

### S2b — Validazione quantità digitate negli spinbox in Cassa
- **`ks/ctk_items/ctk_spinbox.py`**: aggiunto binding `<KeyRelease>` sull'entry, `parse_int()` (intero valido entro `[min, max]` senza modificare/arrotondare ciò che è stato digitato) e gestione sicura in `add()` mantenendo invariato il comportamento di `+` e `−`.
- **`ks/ui/ks_cassa.py`**: `_collect_qty_state()` valida tutte le quantità di prodotti (`0–200`), menu (`0–100`), buoni venduti (`0–100`) e buoni usati (`0–sb.max` dinamico). Su valore invalido mostra un avviso rosso leggibile con nome campo e intervallo nel riepilogo (`qty_error_label`), imposta il totale su `--`, conserva il testo digitato e blocca la conferma; `_sync_voucher_limits(clamp=False)` evita di sovrascrivere quantità digitate oltre il limite dinamico.
- **`ks/i18n/it.json`, `ks/i18n/en.json`**: aggiunta chiave `pos.error.invalid_qty`.
- **Test automatici**: `tests/test_phase2_ui.py` (`test_s2b_typed_spinbox_quantity_validation`).

---

## 2. Ottimizzazione, valuta e correzioni UX

### O1 — Reset Cassa senza ricostruire i widget
- **`ks/ui/ks_cassa.py`**: aggiunti `_compute_catalog_signature()`, `_reset_spinboxes()` e `_catalog_rebuild_count`. `reload_catalog()` ricostruisce i pannelli solo se il catalogo/prezzi/valuta/ordini storici cambiano; su conferma ordine o `Pulisci` riusa gli spinbox esistenti azzerando le quantità. Su errore di salvataggio o eliminazione il form resta intatto.
- **Test automatici**: `tests/test_phase2_ui.py` (`test_o1_reset_without_widget_rebuild_and_preserve_on_save_error`).

### Valuta live (Blocco 1)
- **`ks/ctk_items/ctk_spinbox.py`**: aggiunto `set_text()` per aggiornare l'etichetta dello spinbox senza alterarne la quantità.
- **`ks/ui/ks_cassa.py`**: aggiunto `update_currency()` per aggiornare i simboli di valuta su spinbox e totali mantenendo ordine in corso, prezzi storici e importi (senza conversioni).
- **`ks/ui/ks_dimensions.py`**: aggiunti `refresh_previews()` su `_MenusTab` e `_RecipesTab` e `DimensionsScreen.refresh_currency()` per aggiornare i simboli nelle anteprime anche su tab con modifiche non salvate (`dirty == True`).
- **`ks_main.py`, `ks/ui/ks_settings.py`**: `GeneralSettingsScreen.on_save_click()` chiama `app.on_currency_updated()` quando cambia solo la valuta (senza cambio lingua o tema), evitando di ricostruire l'intero workspace.
- **Test automatici**: `tests/test_phase2_ui.py` (`test_currency_change_updates_cassa_and_dimensions_without_losing_state`).

### Altri bug risolti (Blocco 2) e Gestione Dimensioni
- **Anteprime Menu e Ricette su schede `dirty`**: `DimensionsScreen.refresh_tabs()` aggiorna le anteprime in-place via `refresh_previews()` anche quando `_MenusTab` o `_RecipesTab` ha modifiche non salvate.
- **Ordini storici consecutivi**: `CassaScreen.on_load_invoice_click()` re-inizializza `historical_menu_discounts`, `historical_voucher_values` e `historical_voucher_prices` ai listini correnti prima di applicare gli override della fattura caricata, evitando residui tra due caricamenti consecutivi.
- **Salvataggio primo prodotto con `"Generale"`**: `_ProductsTab.on_save_click()` pre-valida tutte le righe prima di creare `"Generale"` e, se il salvataggio fallisce, rimuove un'eventuale `"Generale"` appena creata e rimasta non referenziata; se esistono già categorie, `"Generale"` non viene aggiunta.
- **Lookup e cancellazione cross-tab in Dimensioni**: `DimensionsScreen.refresh_tabs()` aggiorna gli altri tab dopo ogni salvataggio; `_BaseTableTab.remove_entry()` mostra `dim.cannot_delete_ref_dirty` se un altro tab ha modifiche non salvate.
- **Test automatici**: `tests/test_phase2_ui.py` (`test_scenario_9_empty_project_guided_state`, `test_empty_project_product_creates_generale_only_on_save`, `test_delete_product_then_delete_category_with_unsaved_warning`, `test_block2_dirty_menu_preview_consecutive_historical_and_failed_generale`).

### Ottimizzazioni mirate in Cassa (Blocco 3)
- **`ks/ui/ks_cassa.py`**:
  - Rimossa la lettura inutilizzata `self.categories = self.dc.get_table_dicts("categories", active_only=True)` in `reload_catalog()`.
  - Precalcolati in `reload_catalog()` `_prod_cats`, `_menus_by_id` e `_menu_final_prices`, evitando la doppia chiamata a `dc.compute_menu_prices()` tra `_compute_catalog_signature()` e `_rebuild_menus_panel()` e le ricostruzioni ripetute su cambio quantità/salvataggio.
  - Passato `prod_qtys` (e `menu_qtys`) da `on_product_qty_changed()` a `_sync_voucher_limits()`.
  - `_refresh_invoice_dropdown()` legge `self.dc.database["invoices"]["invoice_id"].to_list()` senza convertire tutte le righe in `dict`.

---

## 3. Prestazioni (Benchmark A/B Blocco 3)

- **Condizioni**: confronto a coppie su due copie temporanee isolate esterne al repo (**A** = Blocchi 1+2 senza Blocco 3; **B** = Blocchi 1+2+3; unico file diverso verificato: `ks/ui/ks_cassa.py`), stesso interprete `.venv\Scripts\python.exe`, stampa disattivata (`printer_name=None`), catalogo finto identico (6 categorie, 40 prodotti, 8 menu con regole, 4 buoni, 100 fatture iniziali) ripristinato prima di ogni esecuzione; processi nuovi dopo 1 riscaldamento e 6 confronti alternati (`A→B` / `B→A`), verificando 5 salvataggi riusciti (`105` fatture finali).
- **Risultati (mediana `[min..max]` su 6 confronti)**:
  - **Apertura Cassa (`open_ms`)**: **2952.11** `[2135.33..3442.30]` ms → **2745.74** `[2352.66..3035.60]` ms (più rapida nella mediana, con intervalli sovrapposti).
  - **20 cambi quantità (`qty20_ms`)**: **53.36** `[43.41..67.67]` ms → **51.59** `[44.56..56.20]` ms (nessun rallentamento, nella variabilità).
  - **5 salvataggi (`save5_ms`)**: **127.88** `[118.59..148.62]` ms → **130.12** `[120.97..178.45]` ms (nessun rallentamento netto o ripetuto: la differenza rientra nella variabilità tra esecuzioni).

---

## 4. Distinzione delle verifiche

- **Test automatici**: `uv run --link-mode=copy python -m unittest discover -s tests -v` — **51/51 `OK`** (coprono S1a, S1b, S2a, S2b, O1, Dimensioni, Blocco 1 e Blocco 2).
- **Benchmark isolato**: 6 confronti alternati A/B in processi separati su catalogo finto con stampa disattivata.
- **Verifiche fatte a mano sulla finestra reale**:
  - Avviso sconto extra invalido nella riga Sconti, creazione categoria/prodotto su progetto nuovo e blocco cancellazione categoria con prodotto collegato;
  - Controllo contatori Cassa/Dimensioni dopo salvataggio, `Pulisci`, cambio prezzo e riproduzione iniziale del cambio valuta.
- **Ancora da provare a mano sulla finestra reale dopo gli ultimi fix**:
  1. Cambio valuta (`€` → `$`) con ordine in corso in Cassa e modifiche non salvate (`dirty`) in Dimensioni.
  2. Caricamento consecutivo di due ordini storici diversi (con prezzi/sconti differenti) senza passare da `Pulisci`.

---

## 5. Inventari in sola lettura (S4, S5) e fuori scope
- **S4** (dati salvati/stampati/errori della Cassa) e **S5** (inventario dipendenze in `pyproject.toml`): svolti in sola lettura nei report di sessione.
- Moduli **O2–O6**, **S3**, **S6–S7**, schema DBML/JSON e moduli di analisi Fase 4 (SQL/report/ML) non modificati.
