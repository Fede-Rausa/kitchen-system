---
trigger: always_on
---

# Kitchen System — Processo QA Permanente

Questa regola definisce il flusso operativo e il gate qualità per ogni modifica su Kitchen System (branch `feat/modular-v2`). È un **processo di lavoro** (non installare hook Git né modificare permessi o impostazioni globali).

## Ruoli e separazione
- **Coordinatore / Builder**: sviluppa su `feat/modular-v2`, esegue i test automatici e prepara una build precisa da verificare (`HEAD`, stato/diff locale, percorso temporaneo isolato di prova e checklist).
- **Tester (`gui-tester`)**: definito in `.agents/agents/gui-tester.md` (oppure in una chat separata dedicata al solo QA se l'IDE non supporta il subagente custom). Il tester **riproduce e riporta**, non corregge mai il codice.

## Ciclo di verifica e correzione
1. **Consegna build al tester**: il coordinatore fornisce commit `HEAD`, stato/diff locale, cartella usa e getta isolata (sia per la working directory di avvio che per `projects/`) e la checklist degli scenari da provare.
2. **Esecuzione QA**: il tester verifica la vera finestra Windows CustomTkinter secondo `.agents/agents/gui-tester.md` e produce un report con esito per scenario (`PASS` / `FAIL` / `BLOCCATO` / `NON ESEGUITO`) ed evidenze.
3. **Fix mirati**: il builder corregge **solo** i problemi riportati e riproducibili, con patch minime e test di regressione automatici quando praticabili.
4. **Re-verifica**: la nuova build viene riconsegnata allo stesso tester (o a un altro indipendente dal builder), che riprova i bug uno per uno e rilancia la checklist completa.

## Gate di qualità
- **Nessun commit** prima che i test automatici e la verifica GUI reale risultino entrambi **`VERIFICATO`** sulla **stessa build** (esito `VERIFICATO` = tutti gli scenari richiesti `PASS` sulla build finale, bug riprovati e nessuna regressione; non significa "zero bug").
- **Nessun push, merge o switch di branch** non richiesto.
- **Nessun aggiramento**: non passare a moduli successivi (es. `M6`–`M8` / Fase 3) per aggirare un blocco o un bug aperto.
