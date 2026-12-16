# Azioni ed eventi { #actions-and-events }

Questa pagina spiega come inserire, disinserire e attivare scenari da plance e automazioni, e come le automazioni possono reagire agli eventi dell'integrazione. Il [riferimento](#actions) alla fine elenca ogni campo.

## Da una plancia { #from-a-dashboard }

La [plancia](dashboard.md) dell'integrazione dispone tutto questo per te, e segue le opzioni. Per costruirne una tua:

*   **Le schede dell'integrazione**: le [schede di allarme](alarm-cards.md) mostrano la centrale con i suoi scenari, un'area, le sue zone o gli eventi, e chiedono conferma prima di ogni comando, con *Inserisci comunque* e *Inserisci con esclusione* quando ci sono zone non pronte.
*   **L'intera centrale**: aggiungi l'entità del pannello di allarme alla scheda *Pannello degli Allarmi* di Home Assistant. I suoi pulsanti attivano gli scenari che hai associato nelle [opzioni](options.md#initial-options).
*   **Un'area**: aggiungi l'interruttore dell'area (acceso inserisce, spento disinserisce) o il suo selettore della modalità di inserimento (scegli la modalità). Una scheda riquadro con la funzione delle opzioni del selettore mostra le modalità come elenco:

    ![Schede riquadro di un'area](images/area-card-light.webp#only-light){ width="400" }
    ![Schede riquadro di un'area](images/area-card-dark.webp#only-dark){ width="400" }

*   **Uno scenario**: aggiungi il suo pulsante.
*   **Un'uscita**: aggiungi il suo interruttore o la sua luce (vedi [Uscite](entities.md#outputs)).

## Inserire aree dalle automazioni { #arming-areas-from-automations }

Usa l'azione **Inserisci area** per inserire o disinserire una o più aree di una centrale con un solo comando, così cambiano insieme. Nell'editor delle automazioni, aggiungi l'azione **Inserisci area**, scegli la centrale, seleziona le aree e scegli la modalità:

![L'azione Inserisci area](images/action-arm-area.webp){ width="600" }

In YAML, `areas` sono i numeri delle aree come sulla centrale:

```yaml
action: inim_smartliving_alarm.arm_area
data:
  config_entry_id: your_config_entry_id
  areas: [1, 3]
  mode: partial
```

Per dare a ogni area la sua modalità nello stesso comando, usa `area_modes` al posto di `areas` e `mode`; le aree non elencate restano come sono:

```yaml
action: inim_smartliving_alarm.arm_area
data:
  config_entry_id: your_config_entry_id
  area_modes:
    "1": partial
    "2": total
    "5": disarm
```

Per attivare uno scenario da un'automazione, usa **Attiva scenario** (vedi [più avanti](#action-activate-scenario)). Puoi provare qualsiasi azione da **Impostazioni** → **Strumenti** → **Azioni** (nelle versioni precedenti alla 2026.11, **Strumenti per sviluppatori** → **Azioni**).

## Reset delle memorie allarmi { #resetting-the-alarm-memory }

Dopo un allarme, la centrale conserva la memoria allarmi delle aree coinvolte finché non se ne fa il reset; i sensori *Area N memoria allarmi* la mostrano. L'azione **Reset allarme** fa il reset di ogni area della centrale che ha memorie allarmi o manomissioni:

```yaml
action: inim_smartliving_alarm.alarm_reset
target:
  entity_id: alarm_control_panel.your_panel_name
```

Puoi avviarla da uno script, da un'automazione o da un pulsante in una plancia.

Anche il pulsante **Stop sirene e reset allarmi** (vedi [Sirene e chiamate](entities.md#sirens-and-calls)) fa il reset degli allarmi, in un modo diverso:

| | Azione *Reset allarme* | Pulsante *Stop sirene e reset allarmi* |
|---|---|---|
| Aree azzerate | ogni area del tuo codice utente con memorie allarmi o manomissioni, un comando per ciascuna | ogni area che il tuo codice utente può usare, in un solo comando |
| Serve prima la lettura dello stato della centrale | sì: non fa nulla finché lo stato non è stato letto | no |
| Un'area che il tuo codice utente non può usare | resta com'è, senza errori | resta com'è, senza errori |
| Equivale a | il reset di area da una tastiera Inim | *Stop sirene* nell'app Inim |

Entrambi fanno finire un allarme in corso, e questo spegne le sirene. Da un'automazione, premi il pulsante con:

```yaml
action: button.press
target:
  entity_id: button.your_panel_name_stop_sirens
```

## Zone non pronte { #zones-not-ready }

Prima di inserire un'area o attivare uno scenario, l'integrazione chiede alla centrale quali zone non sono pronte per l'inserimento. Tramite l'opzione **Quando le zone non sono pronte** (in **Impostazioni generali**) puoi decidere come si deve comportare l'integrazione:

*   **Rifiuta** (l'impostazione predefinita): non viene inviato nulla. Ricevi un errore che elenca le zone, per esempio *"Area 3 non è stato inserito perché queste zone non sono pronte: Finestra cucina (12)"*.
*   **Inserisci comunque e avvisa**: il comando viene inviato e una notifica elenca le zone. Possono far scattare un allarme se non vengono chiuse o escluse in tempo.

    ![La notifica dopo un inserimento con una zona non pronta](images/zones-not-ready-notification.webp){ width="480" }

`force: true` nelle azioni **Inserisci area** e **Attiva scenario** inserisce comunque per quella chiamata, ignorando l'opzione precedente. Il disinserimento non viene mai controllato. In ogni caso, viene generato l'evento [`inim_smartliving_alarm_zones_not_ready`](#event-zones-not-ready), per esempio per annunciare le zone aperte.

??? note "Quali comandi vengono controllati, e la regola della centrale"

    *   **Controllati**: l'interruttore dell'area, il selettore della modalità di inserimento e **Inserisci area** (inserimento di un'area), e il pulsante dello scenario, il pannello di allarme e **Attiva scenario** (attivazione di uno scenario).
    *   **Più aree insieme** (**Inserisci area** con più di un'area, oppure `area_modes`): alla centrale viene chiesto area per area, e una zona di due di quelle aree viene aggiunta dal calcolo dell'integrazione, dalla programmazione delle zone e dall'ultima lettura, perché la risposta di nessuna delle due aree la elenca finché l'altra è ancora disinserita.
    *   Le zone che la centrale esclude da sola all'inserimento (zone ad autoesclusione) non vengono elencate: ognuna arriva come [evento *Esclusioni*](#automations-on-the-panels-events) quando la centrale l'ha registrata.
    *   L'installatore può anche impostare la centrale stessa per non consentire l'inserimento con zone non pronte. L'integrazione legge questa impostazione con la configurazione della centrale e la mostra nel sensore *Rifiuta l'inserimento con zone non pronte* (e come `panel_refuses_not_ready` nell'evento). Quando è attiva, la centrale rifiuta un comando del genere anche quando inserisci comunque o usi `force`: l'integrazione lo invia lo stesso, il messaggio dice che la centrale l'ha rifiutato, e l'`action` dell'evento è `refused_by_panel`. Questa impostazione sulla centrale non può essere bypassata dall'integrazione.
    *   La regola della centrale dipende dalla programmazione di ogni zona (per esempio, le zone ritardate non bloccano l'inserimento totale, e le zone con `no_arming_if_not_ready` bloccano ogni modalità), quindi può lasciar passare zone che l'integrazione elenca. Quando l'impostazione è disattivata, la centrale inserisce qualunque cosa dica la programmazione delle zone.

## Inserire con esclusione { #arm-with-bypass }

`bypass_not_ready: true` in **Inserisci area** o **Attiva scenario** esclude le zone non pronte, poi inserisce, nella stessa sessione di comando:

```yaml
action: inim_smartliving_alarm.arm_area
data:
  config_entry_id: your_config_entry_id
  areas: [1]
  mode: total
  bypass_not_ready: true
```

*   **Le zone ritardate restano come sono**: le zone di tipo ritardato, ritardato visualizzabile e percorso. Una zona così di solito è aperta perché stai uscendo; chiudila prima che finisca il tempo di uscita.
*   **Non viene inviato nulla** quando una zona da escludere non può esserlo: è programmata come non escludibile, nessuna delle sue aree è del tuo codice utente, oppure il suo terminale non è in nessuno slot fisico. Non viene inviato nulla neanche quando una zona ritardata non pronta è in un'area inserita in modalità **istantanea**: la modalità istantanea non ha tempo di uscita, quindi quella zona impedirebbe l'inserimento. Il messaggio elenca le zone.
*   Se la centrale rifiuta un'esclusione, o l'inserimento non riesce, le zone escluse fino a quel momento vengono reincluse, e l'azione non riesce con il motivo dato dalla centrale.
*   Non si può usare insieme a `force`.

Viene generato l'evento [`inim_smartliving_alarm_zones_not_ready`](#event-zones-not-ready) con `action: armed_with_bypass` e le zone escluse in `bypassed`, e una notifica le elenca.

### Reincluse al disinserimento { #included-again-on-disarm }

Home Assistant ricorda le zone escluse in questo modo, anche dopo un riavvio, e **le reinclude appena una delle loro aree viene disinserita**, ovunque venga disinserita: da una tastiera, dall'app Inim, dal cloud o da Home Assistant. Un disinserimento parziale reinclude solo le zone delle aree disinserite.

*   Subito prima viene riletta l'inclusione: una zona già inclusa (dalla programmazione della centrale stessa, o da te) viene solo dimenticata.
*   Se la centrale non è raggiungibile o è in programmazione, Home Assistant riprova all'aggiornamento successivo.
*   Se la centrale rifiuta, la zona resta esclusa e una riparazione elenca le zone ancora escluse. Includile con i loro interruttori di esclusione; Home Assistant riprova la prossima volta che una delle loro aree viene disinserita.
*   Ogni volta che delle zone vengono reincluse, viene generato l'evento [`inim_smartliving_alarm_zones_not_ready`](#event-zones-not-ready) con `action: reincluded`.

??? note "Se un'area viene disinserita e reinserita in un attimo"

    Home Assistant vede un disinserimento quando legge le aree, ogni 2 secondi per impostazione predefinita (vedi [Aggiornamento](options.md#polling)), oppure una volta per intervallo di lettura in [modalità aggiornamento lento](options.md#slow-polling-mode). Se un'area viene disinserita e reinserita tra due letture, il disinserimento non viene visto. Una zona non viene mai reinclusa mentre tutte le sue aree sono inserite (una zona aperta inclusa in aree inserite potrebbe far scattare un allarme), quindi resta esclusa e viene reinclusa al disinserimento successivo che Home Assistant vede.

## Il registro eventi in una plancia { #the-event-log-on-a-dashboard }

Una scheda Markdown mostra gli ultimi eventi del [sensore del registro eventi](entities.md#sensors). Sostituisci `sensor.home_event_log` con l'ID del tuo sensore del registro eventi:

```yaml
type: markdown
title: Eventi allarme
content: >-
  {% for e in (state_attr('sensor.home_event_log', 'event_log') or [])[:10] %}
  - {{ as_timestamp(e.timestamp) | timestamp_custom('%d/%m %H:%M') }}
  · {{ e.description_local }}{% if e.authorized_by %} · {{ e.authorized_by }}{% endif %}{% if e.affected_areas and e.affected_areas != 'None' %} · {{ e.affected_areas }}{% endif %}
  {% endfor %}
```

La [scheda degli eventi](alarm-cards.md#events-card) mostra gli eventi per giorno, con i filtri e ogni dettaglio di un evento.

## Automazioni sugli eventi della centrale { #automations-on-the-panels-events }

Le [entità evento](entities.md#panel-events) della centrale (*Allarmi*, *Manomissioni*, *Guasti*, *Inserimenti*, *Esclusioni*, *Accessi*) attivano le automazioni quando la centrale registra qualcosa. Nell'editor delle automazioni, aggiungi un attivatore sullo stato dell'entità e, come condizione, il tipo di evento che ti interessa; i dati dell'evento sono gli attributi dell'entità. Negli ID delle entità qui sotto, sostituisci `home` con il nome della tua centrale.

Una notifica per ogni allarme di zona, con la zona:

```yaml
triggers:
  - trigger: state
    entity_id: event.home_events_alarms
    not_from: unavailable
conditions:
  - condition: state
    entity_id: event.home_events_alarms
    attribute: event_type
    state: zone_alarm
actions:
  - action: notify.notify
    data:
      message: "Allarme: {{ state_attr('event.home_events_alarms', 'zone') }}"
```

Quando un guasto finisce, la sua fine arriva con `_ended`, per esempio `mains_failure_ended` su *Guasti*.

Le zone che la centrale ha escluso da sola all'inserimento (zone ad autoesclusione che non erano a riposo) arrivano su *Esclusioni*, con `via: automatic`:

```yaml
triggers:
  - trigger: state
    entity_id: event.home_events_bypass
    not_from: unavailable
conditions:
  - condition: template
    value_template: >-
      {{ trigger.to_state.attributes.event_type == 'zone_bypassed'
         and trigger.to_state.attributes.via == 'automatic' }}
actions:
  - action: notify.notify
    data:
      message: >-
        La centrale ha escluso {{ trigger.to_state.attributes.zone }}
        all'inserimento di {{ trigger.to_state.attributes.areas | join(', ') }}
```

Lascia `not_from: unavailable` nell'attivatore: quando Home Assistant si avvia o l'integrazione viene ricaricata, ogni entità torna da *non disponibile* con il suo ultimo evento, che non è nuovo. Gli eventi arrivano entro l'intervallo di lettura del registro eventi (vedi [Eventi della centrale](entities.md#panel-events)).

## Azioni { #actions }

Nessuna delle azioni restituisce una risposta. Se un comando non viene eseguito, l'azione non riesce, con un messaggio che dice perché (vedi [Quando la centrale rifiuta un comando](troubleshooting.md#when-the-panel-refuses-a-command)).

### Utenti con restrizioni nelle azioni { #restricted-users-in-actions }

*Inserisci area*, *Attiva scenario* e *Reset allarme* hanno un campo `code`, necessario solo quando le esegue un [utente con restrizioni](options.md#restricted-users), per esempio da uno script avviato dal tablet a parete: per disinserire, per un reset allarme, per uno scenario che attiva un'uscita, e per inserire se lo hai scelto. Le azioni del pannello di allarme ricevono il codice allo stesso modo (`code`). Senza codice l'azione non riesce con *inserisci il codice*; con uno errato, con *codice errato*.

Un'automazione viene eseguita senza utente, quindi non ha mai bisogno del codice, anche quando un utente con restrizioni ha cambiato ciò che l'ha attivata. Uno script avviato da un utente viene eseguito come quell'utente.

Il registro (recorder) di Home Assistant conserva i dati di ogni chiamata di azione, campo `code` compreso, nei suoi eventi `call_service`. Le schede di allarme non ce lo mettono mai. Per tenere fuori dal database il codice di uno script, escludi quell'evento nella configurazione del recorder:

```yaml
recorder:
  exclude:
    event_types:
      - call_service
```

### Inserisci area { #action-arm-area }

`inim_smartliving_alarm.arm_area`: inserisce o disinserisce una o più aree di una centrale con un solo comando. Prima dell'inserimento, controlla le zone (vedi [Zone non pronte](#zones-not-ready)).

| Campo | Obbligatorio | Tipo e valori | Predefinito | Esempio |
|---|---|---|---|---|
| `config_entry_id` | sì | la centrale (un elenco delle tue centrali nell'editor) | – | `01J…` |
| `areas` | no | un elenco di numeri di area, come sulla centrale; l'editor elenca le aree importate per nome; obbligatorio con `mode`, se non usi `area_modes` | – | `[1, 3]` |
| `mode` | no | `total`, `partial`, `instant`, `disarm`; obbligatorio con `areas` | – | `partial` |
| `area_modes` | no | al posto di `areas` e `mode`: una modalità per numero di area, `total`, `partial`, `instant` o `disarm`; le aree non elencate restano come sono | – | `{"1": "partial", "2": "total"}` |
| `force` | no | `true` inserisce anche se ci sono zone non pronte | `false` | `true` |
| `bypass_not_ready` | no | `true` esclude prima le zone non pronte (vedi [Inserire con esclusione](#arm-with-bypass)); non insieme a `force` | `false` | `true` |
| `code` | no | il codice degli [utenti con restrizioni](#restricted-users-in-actions); serve solo a loro | – | `"4826"` |

??? note "Quando non riesce"

    *   Con più centrali, l'editor mostra ogni numero di area con il nome che ha su ogni centrale che la importa; la centrale che scegli decide quale viene inserita.
    *   Un'area che non è importata da quella centrale (per esempio, una che hai deselezionato dopo aver scritto l'automazione) viene rifiutata con un messaggio, e non viene inviato nulla.
    *   Un'area che il tuo codice utente non può comandare viene rifiutata con l'errore *Il codice utente … non può comandare …*, e non viene inviato nulla. L'editor elenca solo le aree importate che il tuo codice utente può comandare (vedi [Voci fuori dal tuo codice utente](entities.md#items-outside-your-user-code)).
    *   Non riesce anche quando la centrale non viene trovata o non è caricata, quando ci sono zone non pronte e l'opzione dice *Rifiuta*, e quando la centrale rifiuta il comando.

### Attiva scenario { #action-activate-scenario }

`inim_smartliving_alarm.activate_scenario`: attiva uno scenario della centrale. Prima di attivarlo, controlla le zone (vedi [Zone non pronte](#zones-not-ready)).

| Campo | Obbligatorio | Tipo e valori | Predefinito | Esempio |
|---|---|---|---|---|
| `config_entry_id` | sì | la centrale | – | `01J…` |
| `scenario` | sì | il numero dello scenario, come sulla centrale (da 1); l'editor elenca gli scenari importati per nome | – | `2` |
| `force` | no | `true` lo attiva anche se ci sono zone non pronte | `false` | `true` |
| `bypass_not_ready` | no | `true` esclude prima le zone non pronte (vedi [Inserire con esclusione](#arm-with-bypass)); non insieme a `force` | `false` | `true` |
| `code` | no | il codice degli [utenti con restrizioni](#restricted-users-in-actions); serve solo a loro | – | `"4826"` |

```yaml
action: inim_smartliving_alarm.activate_scenario
data:
  config_entry_id: your_config_entry_id
  scenario: 2
```

Uno scenario che non è importato da quella centrale viene rifiutato con un messaggio. Uno scenario che cambia delle aree, ma nessuna del tuo codice utente, viene rifiutato prima di inviare qualcosa; l'editor elenca solo gli scenari importati che cambiano una delle sue aree. Un'attivazione non riuscita mostra anche una notifica e genera l'evento [`inim_smartliving_alarm_scenario_activation_failed`](#event-scenario-activation-failed).

### Reset allarme { #action-alarm-reset }

`inim_smartliving_alarm.alarm_reset`: fa il reset delle memorie allarmi e manomissioni di ogni area della centrale che ne ha e che il tuo codice utente può comandare. Le altre aree mantengono le loro memorie, senza errori.

| Campo | Obbligatorio | Tipo e valori | Predefinito | Esempio |
|---|---|---|---|---|
| target `entity_id` | sì | l'entità del pannello di allarme della centrale | – | `alarm_control_panel.home` |
| `code` | no | il codice degli [utenti con restrizioni](#restricted-users-in-actions); serve solo a loro | – | `"4826"` |

Le entità di altre integrazioni nel target vengono ignorate. Se l'integrazione della centrale non è caricata, l'azione non riesce, con un messaggio.

### Rileggi la configurazione della centrale { #action-reread-panel-configuration }

`inim_smartliving_alarm.reread_panel_configuration`: rilegge la configurazione della centrale e ricarica l'integrazione, come il pulsante con lo stesso nome (vedi [Configurazione](setup.md#re-reading-the-panel-configuration)).

| Campo | Obbligatorio | Tipo e valori | Predefinito | Esempio |
|---|---|---|---|---|
| `config_entry_id` | sì | la centrale | – | `01J…` |

```yaml
action: inim_smartliving_alarm.reread_panel_configuration
data:
  config_entry_id: your_config_entry_id
```

Non riesce, e mantiene la configurazione salvata, quando la centrale non è raggiungibile, è in programmazione o restituisce una configurazione incompleta.

Solo gli amministratori possono eseguire questa azione o premere il pulsante con lo stesso nome: per qualsiasi altro utente entrambi vengono rifiutati e non viene letto nulla. Le automazioni possono sempre usarli; uno script li usa come l'utente che l'ha avviato.

## Eventi { #events }

Le automazioni possono reagire a questi eventi con un attivatore di tipo evento. Nascono dai comandi dell'integrazione stessa; quello che la centrale registra arriva tramite le [entità evento](entities.md#panel-events).

### Zone non pronte { #event-zones-not-ready }

`inim_smartliving_alarm_zones_not_ready` viene generato ogni volta che un'area viene inserita o uno scenario viene attivato con zone non pronte, sia che il comando sia stato rifiutato, inviato comunque o inviato dopo averle escluse, e ogni volta che zone escluse in quel modo vengono [reincluse al disinserimento](#included-again-on-disarm).

| Campo | Valori |
|---|---|
| `config_entry_id` | la voce di configurazione della centrale |
| `target` | il nome dell'area, più nomi di aree separati da virgole (da **Inserisci area**), o il nome dello scenario; per `reincluded`, le aree disinserite |
| `action` | `refused` (non inviato), `armed_anyway` (inviato con un avviso), `refused_by_panel` (inviato, e la centrale l'ha rifiutato), `armed_with_bypass` (inviato dopo aver escluso delle zone), `reincluded` (zone escluse per inserire sono state reincluse al disinserimento) |
| `zones` | le zone non pronte (per `reincluded`, le zone reincluse), ognuna con `zone_id` (il numero) e `zone_name` (il nome della zona sulla centrale, per esempio `Finestra cucina`, oppure `Zone 12` quando non ne ha uno) |
| `bypassed` | le zone escluse, come in `zones`, con `armed_with_bypass` (le zone ritardate rimaste come sono sono solo in `zones`); vuoto negli altri casi |
| `panel_refuses_not_ready` | `true` o `false`: se la centrale stessa rifiuta l'inserimento con zone non pronte; `null` prima che la configurazione sia stata riletta da questa versione |

```yaml
triggers:
  - trigger: event
    event_type: inim_smartliving_alarm_zones_not_ready
```

### Attivazione dello scenario non riuscita { #event-scenario-activation-failed }

`inim_smartliving_alarm_scenario_activation_failed` viene generato ogni volta che uno scenario non si può attivare: dal pannello di allarme, da un pulsante di scenario o da **Attiva scenario**. Uno scenario rifiutato perché ci sono zone non pronte genera entrambi gli eventi.

| Campo | Valori |
|---|---|
| `entity_unique_id` | l'ID univoco dell'entità che l'ha attivato, oppure `<entry id>_activate_scenario_action` per l'azione **Attiva scenario** |
| `entity_name` | il nome di quell'entità, oppure il titolo della voce della centrale per l'azione |
| `action` | cosa è stato chiesto, in inglese, per esempio `arm away`, `activate scenario 'Night'` (l'azione) o `activate scenario 'Night' (index 1)` (un pulsante di scenario) |
| `scenario_index` | il numero dello scenario meno 1 |
| `scenario_name` | il nome dello scenario |
| `reason` | `zones_blocked`, `no_areas_identified`, `unknown_zones_error`, `no_data_available`, `disarm_failed`, `panel_programming`, `command_failed`, `not_in_user_code` (non inviato: lo scenario non cambia nessuna delle aree del tuo codice utente), `unknown`, oppure il motivo dato dalla centrale (vedi sotto), tranne `open_zones` e `refused`, che danno `zones_blocked` o `unknown_zones_error` |
| `panel_result` | il motivo della centrale quando ha rifiutato il comando (compresi `open_zones` e `refused`), `unknown` per un motivo che l'integrazione non conosce, oppure `null` quando la centrale non l'ha rifiutato |
| `blocking_zones` | le zone che l'hanno bloccato, ognuna con `zone_id`, `zone_name`, `status` (`not_ready`, `alarmed`, `short` o `tamper`) e `areas` (per nome) |
| `message` | una descrizione, sempre in inglese, qualunque sia la lingua di Home Assistant |

I motivi della centrale sono `invalid_code`, `open_zones`, `code_not_enabled`, `already_in_state`, `slot_out_of_range`, `slot_not_connected`, `null_terminal`, `cannot_be_bypassed`, `no_areas`, `double_zone_error`, `output_not_enabled`, `areas_armed` e `refused`; cosa significa ognuno è in [Risoluzione dei problemi](troubleshooting.md#when-the-panel-refuses-a-command).

### Codice errato { #event-wrong-code }

`inim_smartliving_alarm_wrong_code` scatta per ogni codice errato che un [utente con restrizioni](options.md#restricted-users) digita o passa. Il codice non è mai nell'evento né nel log.

| Campo | Valori |
|---|---|
| `config_entry_id` | la voce di configurazione della centrale |
| `target` | a cosa era destinato il comando: aree, uno scenario, la centrale |
| `source` | `alarm_cards`, `action` o `alarm_panel` |
| `user_id` | l'ID dell'utente |
| `waiting` | `true` quando era il quinto codice errato di seguito: i codici di quell'utente sono rifiutati per 60 secondi, e una notifica lo dice |

## Comandare le uscite { #switching-outputs }

Vedi [Uscite](entities.md#outputs).
