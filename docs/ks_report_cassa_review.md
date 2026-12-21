# Kitchen System — Report modifiche Cassa & Dimensioni (`opt/cassa-review`)

- **Branch**: `opt/cassa-review` (base `10caa73`)
- **Suite di test**: `uv run --link-mode=copy python -m unittest discover -s tests -v` — **49/49 `OK`**

---

## 1. Sicurezza e integrità dei dati

### S1a — Eliminazione ultimo ordine (`delete_last_invoice`)
- **`ks/datacenter/ks_datacenter.py`**: in `delete_last_invoice()`, prima di scrivere su disco vengono preparati lo snapshot originale (`backup`) e i DataFrame filtrati (`updated`) per tutte e 5 le tabelle (`orders_products`, `orders_menu_used`, `orders_voucher_used`, `orders_voucher_sold`, `invoices`). Se una scrittura fallisce, ripristina lo stato in memoria (`self.database` e `update_sql_context()`), tenta il ripristino su disco di tutti i CSV già toccati (incluso il file della scrittura fallita) e, se il ripristino non riesce del tutto, solleva `RuntimeError` elencando i file CSV incerti. *(Rollback best-effort su errori di scrittura/I/O; non garantisce recupero da crash o spegnimento improvviso.)*
- **`ks/ui/ks_cassa.py`**: `on_delete_last_click()` intercetta le eccezioni di `delete_last_invoice()`, mostra `CTkMessagebox` di errore e non pulisce il form né imposta lo stato di successo.
- **Test**: `tests/test_phase1.py` (`test_delete_last_invoice_rollback_on_mid_write_error`, `test_delete_last_invoice_reports_uncertain_files_on_restore_failure`), `tests/test_phase2_ui.py` (`test_delete_last_invoice_failure_does_not_show_success`).

### S1b — Scritture sicure JSON e protezione `settings.json` illeggibile
- **`ks/datacenter/ks_general_settings.py`**:
  - Aggiunto `_write_json_safe(path, payload)` che scrive su file temporaneo nella stessa cartella (`tempfile.mkstemp`), chiude il descrittore ed esegue `os.replace` solo a scrittura riuscita; in caso di errore lascia intatto il file originale, rimuove solo il temporaneo e rilancia l'eccezione.
  - `ProjectSettings.save()` usa `_write_json_safe`.
  - Introdotta `UnreadableSettingsError(ValueError)`: `ProjectSettings.load()` la solleva se `settings.json` esiste ma è illeggibile o non è un oggetto JSON valido, senza sovrascriverlo con i default; invariata la creazione dei default quando il file manca.
- **`ks/datacenter/printer_engine.py`**: `ensure_default_templates()` e `save_template()` usano `_write_json_safe` lasciando invariati formato, gestione dei file mancanti e comportamento dei template.
- **`ks_main.py`**: `App.open_project()` verifica `ProjectSettings(path)` prima di alterare `active_project_dir`, `project_settings`, `dc`, `app_config` o il workspace; intercetta solo `UnreadableSettingsError`, mostra `"Impossibile aprire il progetto: il file delle impostazioni non è leggibile. Il file non è stato modificato."` in `CTkMessagebox` e lascia intatti file e progetto già aperto.
- **Test**: `tests/test_phase1.py` (`test_s1b_settings_safe_write_and_unreadable_preserved`), `tests/test_phase2_ui.py` (`test_s1b_open_project_unreadable_settings_preserves_active_project_and_file`), `tests/test_phase3.py` (esteso `test_template_validation_unreadable_and_path_traversal`).

### S2a — Validazione sconto extra in Cassa
- **`ks/ui/ks_cassa.py`**:
  - `_parse_special_discount()` è la regola condivisa tra anteprima (`update_totals_ui`) e conferma (`on_confirm_click`): accetta solo importi finiti `>= 0.0` (preservando campo vuoto -> `0.0` e formati `.` / `,`).
  - Su input invalido (`abc`, `-1`, `nan`, `inf`), l'avviso viene mostrato in rosso direttamente nella riga **Sconti** del riepilogo, il totale mostra `--`, e `Conferma ordine` viene disabilitato senza salvare nulla.
- **Test**: `tests/test_phase2_ui.py` (`test_s2a_special_discount_validation`).

### S2b — Validazione quantità digitate negli spinbox in Cassa
- **`ks/ctk_items/ctk_spinbox.py`**: aggiunto binding `<KeyRelease>` sull'entry, `parse_int()` (intero valido entro `[min, max]` senza modificare/arrotondare ciò che è stato digitato) e gestione sicura in `add()` mantenendo invariato il comportamento di `+` e `−`.
- **`ks/ui/ks_cassa.py`**: `_collect_qty_state()` valida tutte le quantità di prodotti (`0–200`), menu (`0–100`), buoni venduti (`0–100`) e buoni usati (`0–sb.max` dinamico). Su valore invalido mostra un avviso rosso leggibile con nome campo e intervallo nel riepilogo (`qty_error_label`), imposta il totale su `--`, conserva il testo digitato e blocca la conferma; `_sync_voucher_limits(clamp=False)` evita di sovrascrivere quantità digitate oltre il limite dinamico.
- **`ks/i18n/it.json`, `ks/i18n/en.json`**: aggiunta chiave `pos.error.invalid_qty`.
- **Test**: `tests/test_phase2_ui.py` (`test_s2b_typed_spinbox_quantity_validation`).

---

## 2. Ottimizzazione e usabilità

### O1 — Reset Cassa senza ricostruire i widget
- **`ks/ui/ks_cassa.py`**: aggiunti `_compute_catalog_signature()`, `_reset_spinboxes()` e `_catalog_rebuild_count`. `reload_catalog()` ricostruisce i pannelli solo se il catalogo/prezzi/valuta/ordini storici cambiano; su conferma ordine o `Pulisci` riusa gli spinbox esistenti azzerando le quantità. Su errore di salvataggio o eliminazione il form resta intatto.
- **Test**: `tests/test_phase2_ui.py` (`test_o1_reset_without_widget_rebuild_and_preserve_on_save_error`).

### Correzioni su Gestione Dimensioni
- **`ks/ui/ks_dimensions.py`, `ks_main.py`**:
  - Aggiunto `DimensionsScreen.refresh_tabs()` chiamato da `App.on_dimensions_updated()` così la creazione/modifica di categorie, prodotti o altri lookup aggiorna subito anche le altre schede di `Gestione Dimensioni`.
  - `_ProductsTab`: rimosso il blocco obbligatorio di creazione categoria; su progetto senza categorie propone `"Generale"` e la crea solo al salvataggio di un prodotto valido (mai su annullamento/ripristino, né se esistono già altre categorie).
  - `_BaseTableTab.remove_entry()`: se un elemento è ancora referenziato e ci sono altri tab con modifiche non salvate (`dirty`), mostra `dim.cannot_delete_ref_dirty` indicando quali schede salvare prima.
- **`ks/i18n/it.json`, `ks/i18n/en.json`**: aggiunta chiave `dim.cannot_delete_ref_dirty`.
- **Test**: `tests/test_phase2_ui.py` (`test_scenario_9_empty_project_guided_state`, `test_empty_project_product_creates_generale_only_on_save`, `test_delete_product_then_delete_category_with_unsaved_warning`).

---

## 3. Inventari in sola lettura (S4, S5) e moduli non modificati
- **S4** (dati salvati/stampati/errori della Cassa) e **S5** (inventario dipendenze in `pyproject.toml`): completati in sola lettura nei report della sessione.
- Moduli **O2–O6**, **S3**, **S6–S7**, schema DBML/JSON e moduli di analisi (SQL/report/ML) non modificati.
