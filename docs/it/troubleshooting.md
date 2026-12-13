# Risoluzione dei problemi { #troubleshooting }

Parti dalla tabella: trova il tuo problema, poi segui il collegamento per i dettagli.

| Problema | Cosa controllare |
|---|---|
| La configurazione viene rifiutata | Il messaggio nel modulo: vedi [Perché la configurazione può essere rifiutata](setup.md#why-the-setup-can-be-refused). |
| Home Assistant non riesce a collegarsi | Indirizzo, porta, rete, firewall: vedi [Connessione impossibile](#cannot-connect). |
| **Cerca nella rete** non trova nessuna scheda | Stessa sottorete, porte UDP libere: vedi [La ricerca non trova nessuna scheda](#search-finds-no-board). |
| Un comando non riesce, con un messaggio | Il messaggio dice perché: vedi [Quando la centrale rifiuta un comando](#when-the-panel-refuses-a-command). |
| Un comando viene rifiutato con *non consentito agli utenti con restrizioni* | L'utente ha restrizioni: vedi [Utenti con restrizioni](options.md#restricted-users). |
| Un utente con restrizioni ha dimenticato il codice, o ha digitato troppi codici errati | Vedi [Codice dimenticato](#forgot-the-code) e [Troppi codici errati](#too-many-wrong-codes). |
| L'inserimento viene rifiutato perché ci sono zone non pronte | Chiudi o escludi le zone, oppure inserisci comunque: vedi [Zone non pronte](actions-events.md#zones-not-ready). |
| I comandi non riescono con "la centrale è in programmazione" | Attendi il termine della programmazione: vedi [Modalità programmazione](#programming-mode). |
| Nomi, zone o scenari non sono aggiornati | Usa **Rileggi la configurazione della centrale**: vedi [Configurazione](setup.md#re-reading-the-panel-configuration). |
| È elencata una riparazione: la programmazione della centrale è cambiata, il suo orologio non è giusto, delle zone sono ancora escluse, un utente con restrizioni è stato rimosso | Vedi [Riparazioni](#repairs). |
| Home Assistant chiede il PIN, o il nome utente e la password di una scheda SmartLAN/G | Vedi [Quando il PIN non viene più accettato](setup.md#reauthentication). |
| Entità mancanti, in eccesso o non aggiornate | Vedi [Entità mancanti o non aggiornate](#entities-missing-or-not-updating). |
| L'app Inim o il software dell'installatore non riescono a collegarsi in locale | Attiva la modalità aggiornamento lento: vedi [L'app Inim](#the-inim-app-cannot-connect-locally). |
| Entità non disponibili per un po' dopo una modifica alla programmazione della centrale | Vedi [Dopo una modifica alla programmazione della centrale](#after-the-panels-programming-was-changed). |
| La plancia dice *Timeout waiting for strategy element … to be registered* | Ricarica la pagina: vedi [La plancia non si è caricata](#the-dashboard-did-not-load). |
| Segnalare un problema | Allega un [report di sistema](system-report.md) alla issue su GitHub e, se puoi, un [log di debug](#debug-log). |

## Quando la centrale rifiuta un comando { #when-the-panel-refuses-a-command }

L'inserimento, il disinserimento, l'esclusione di una zona, l'attivazione di uno scenario, il reset delle memorie allarmi, il comando di un'uscita e la modifica di un termostato non riescono, con un messaggio, quando non vengono eseguiti. Il messaggio dice quale di tre cose è successa.

**1. L'integrazione non ha inviato il comando.**

*   Prima di inserire o attivare uno scenario, l'integrazione controlla le zone (vedi [Zone non pronte](actions-events.md#zones-not-ready)). Se alcune non sono pronte e l'opzione dice *Rifiuta*, il messaggio le elenca e alla centrale non viene inviato nulla.
*   Il tuo codice utente non può comandare l'area, la zona o lo scenario (*"Il codice utente 2 - Anna non può comandare Garage: non è stato inviato nulla."*): la centrale rifiuterebbe il comando, quindi non viene inviato. Usa un PIN il cui codice utente ha quell'area sulla centrale, oppure vedi [Voci fuori dal tuo codice utente](entities.md#items-outside-your-user-code).
*   Mentre la centrale è in programmazione ignora i comandi, quindi non ne viene inviato nessuno (*"Il comando per Area 3 non è stato inviato: la centrale è in programmazione. Riprova al termine della programmazione."*). Se la centrale entra in programmazione mentre un comando viene inviato, il messaggio dice che il comando potrebbe non essere stato eseguito: controlla l'area o la zona, e riprova al termine della programmazione.

**2. La centrale l'ha rifiutato.** Il messaggio dà il motivo della centrale:

| Messaggio | Motivo negli eventi | Cosa fare |
|---|---|---|
| La centrale non ha accettato il PIN | `invalid_code` | Il codice utente è stato cambiato o cancellato sulla centrale: inserisci il PIN attuale quando Home Assistant lo chiede (vedi [Quando il PIN non viene più accettato](setup.md#reauthentication)), oppure con **Riconfigura**. |
| Il PIN non è abilitato | `code_not_enabled` | Il codice utente non comanda quell'area: abilitalo sulla centrale o usa un altro codice. |
| Non consente l'inserimento con zone non pronte | `open_zones` | Chiudi o escludi le zone aperte dell'area, poi inserisci di nuovo. |
| La zona non può essere esclusa | `cannot_be_bypassed` | La programmazione della zona sulla centrale non lo consente. |
| Nessuna delle aree della zona è nel codice utente | `no_areas` | La zona non appartiene a nessuna area, o a nessuna delle aree del tuo codice utente: aggiungine una al codice sulla centrale, oppure usa un altro codice. |
| Errore di zona doppia | `double_zone_error` | La programmazione della zona sulla centrale non lo consente. |
| È già nello stato richiesto | `already_in_state` | Non c'è nulla da fare: la zona o l'area era già come richiesto. |
| Il terminale è fuori intervallo | `slot_out_of_range` | Il terminale della zona o dell'uscita è cambiato sulla centrale: usa **Rileggi la configurazione della centrale**. |
| Il terminale non è collegato | `slot_not_connected` | Come sopra. |
| Il terminale non è utilizzato | `null_terminal` | Come sopra. |
| L'uscita non è abilitata | `output_not_enabled` | Il tuo codice utente non può comandare quell'uscita: abilitala per il codice sulla centrale, oppure deseleziona l'uscita. |
| L'uscita è bloccata mentre le sue aree sono inserite | `areas_armed` | La centrale non lascia cambiare l'uscita mentre le sue aree sono inserite: prima disinseriscile. |
| La centrale ha rifiutato il comando | `refused` | La centrale non ha dato un motivo. |
| La centrale ha rifiutato il comando (codice di risultato N) | `unknown` | La centrale ha dato un motivo che l'integrazione non conosce ancora. |

**3. Il comando non è stato completato.** La centrale non era raggiungibile, oppure la sua risposta non si poteva leggere. Vedi [Connessione impossibile](#cannot-connect); riprova quando la connessione è tornata.

Uno scenario non riuscito mostra anche una notifica e genera l'evento [`inim_smartliving_alarm_scenario_activation_failed`](actions-events.md#event-scenario-activation-failed), con il motivo.

## Riparazioni { #repairs }

Alcune situazioni richiedono un tuo intervento. Home Assistant le elenca in **Impostazioni** → **Sistema** → **Riparazioni**, ciascuna con il nome della centrale; alcune si risolvono da lì con **Invia**. Un PIN che la centrale non accetta più viene chiesto in un modo a parte: vedi [Quando il PIN non viene più accettato](setup.md#reauthentication).

### La programmazione della centrale è cambiata { #repair-configuration-changed }

La programmazione della centrale è diversa dalla configurazione letta in precedenza da Home Assistant: la riparazione elenca cosa è diverso (nomi, zone, scenari, aree, uscite, i permessi del codice utente, periferiche abilitate, opzioni generali o firmware). Se il PIN non corrisponde più a nessun codice utente, Home Assistant chiede invece quello attuale (vedi [Quando il PIN non viene più accettato](setup.md#reauthentication)). Finché non viene riletta, nomi, zone, scenari e uscite in Home Assistant possono non essere aggiornati.

L'integrazione lo controlla da sola all'avvio (a meno che non abbia appena letto la configurazione), una volta alla settimana, al termine della modalità programmazione e dopo che la centrale non ha risposto per un po' (la centrale si riavvia dopo una modifica fatta con il software dell'installatore). Il controllo parte circa un minuto e mezzo dopo, legge la configurazione come **Rileggi la configurazione della centrale** (circa 50 richieste, un paio di secondi con SmartLAN/SI) e non scrive nulla sulla centrale. Mentre l'opzione di sistema **Abilita il rilevamento delle variazioni** della voce è disattivata, non viene fatto né all'avvio né ogni settimana.

*   **Cosa fare:** apri la riparazione e fai clic su **Invia**. Home Assistant rilegge la configurazione e ricarica l'integrazione, come **Rileggi la configurazione della centrale** (vedi [Rileggere la configurazione della centrale](setup.md#re-reading-the-panel-configuration)): opzioni e ID delle entità restano invariati, e aree, zone e scenari aggiunti sulla centrale compaiono, non selezionati, nelle opzioni.
*   **Quando scompare:** quando la configurazione viene riletta (dalla riparazione, dal pulsante o dall'azione, con **Riconfigura**, o quando Home Assistant chiede il PIN), oppure quando un controllo successivo non trova differenze. Fino ad allora resta anche dopo un riavvio.

### L'orologio della centrale è indietro o avanti { #repair-panel-clock }

La centrale registra i suoi eventi con l'ora del proprio orologio. Dagli orari degli eventi che registra mentre Home Assistant la legge, l'integrazione ricava quanto l'orologio della centrale si discosta da quello di Home Assistant, senza leggere altro dalla centrale. La riparazione compare quando l'orologio si discosta di almeno 5 minuti su due eventi di fila.

*   **Perché conta:** la centrale esegue timer, scenari a tempo e programmi dei termostati con il proprio orologio, e il registro eventi ne riporta gli orari.
*   **Cosa fare:** imposta data e ora della centrale da una tastiera (nel menu utente, se il tuo codice lo consente) o rivolgiti all'installatore. Una differenza di circa un'ora esatta di solito dipende dall'opzione *Ora legale automatica* della centrale o dal fuso orario di Home Assistant (**Impostazioni** → **Sistema** → **Generale**): controlla entrambi. Home Assistant non imposta l'orologio della centrale.
*   **Quando scompare:** da sola, quando la centrale registra un evento entro 2 minuti dall'ora di Home Assistant; impostare l'orologio ne registra uno. Fino ad allora resta anche dopo un riavvio.

### Entità non più aggiornate { #repair-leftover-entities }

Le versioni precedenti alla 0.4 creavano entità di zona per terminali che sulla centrale non sono zone (terminali non usati o di uscita). I pulsanti degli scenari e le uscite non vengono più creati quando il tuo codice utente non può usarli: uno scenario che cambia delle aree, ma nessuna del codice, o un'uscita che il codice non può più comandare. Queste entità non vengono più aggiornate. Apri la riparazione e fai clic su **Invia** per rimuoverle da Home Assistant: la riparazione prima le elenca. Automazioni, script e plance che le usano non le troveranno più. Alla centrale non viene inviato nulla. Puoi anche eliminarle tu da **Impostazioni** → **Dispositivi e servizi** → **Entità**; la riparazione scompare quando non ne resta nessuna.

### Zone ancora escluse dopo il disinserimento { #repair-zones-still-bypassed }

Le zone escluse con [*Inserire con esclusione*](actions-events.md#arm-with-bypass) vengono reincluse quando una delle loro aree viene disinserita. Quando la centrale lo rifiuta (per esempio perché il codice utente del tuo PIN è cambiato), le zone restano escluse e la riparazione le elenca.

*   **Cosa fare:** includile con i loro interruttori di esclusione (*Zona N inclusa*), oppure da una tastiera.
*   **Quando scompare:** quando sono incluse, da chiunque. Home Assistant riprova anche la prossima volta che una delle loro aree viene disinserita.

### Un utente con restrizioni è stato rimosso { #repair-restricted-user-removed }

Un utente elencato in [Utenti con restrizioni](options.md#restricted-users) non esiste più. Un utente rimosso e creato di nuovo è un utente nuovo, quindi il tablet non avrebbe più restrizioni.

*   **Cosa fare:** apri le opzioni dell'integrazione, scegli **Utenti con restrizioni**, scegli di nuovo gli utenti e salva.
*   **Quando sparisce:** quando le opzioni vengono salvate; gli utenti che non esistono più vengono tolti.

### Centrale non supportata { #repair-unsupported-panel }

Una centrale senza una mappa di memoria propria (firmware 5.0x, un altro modello) configurata con una versione precedente continua a funzionare con la mappa della SmartLiving 1050: vedi [Limitazioni note](limitations.md#known-limitations). Segnalala su GitHub indicando modello e firmware.

??? note "Accesso installatore lasciato abilitato"

    Non c'è una riparazione: molti utenti lo lasciano abilitato perché l'installatore possa fare assistenza alla centrale. Il sensore *Installatore abilitato* lo mostra, e un'automazione può ricordartelo, per esempio dopo un giorno:

    ```yaml
    triggers:
      - trigger: state
        entity_id: binary_sensor.home_installer_enabled
        to: "on"
        for: "24:00:00"
    actions:
      - action: persistent_notification.create
        data:
          message: "Il codice installatore è ancora consentito sulla centrale."
    ```

## Problemi comuni { #common-problems }

### Connessione impossibile { #cannot-connect }

*   Verifica l'indirizzo IP e la porta della tua scheda SmartLAN.
*   Assicurati che Home Assistant possa raggiungere l'indirizzo della scheda su quella porta (controlla firewall e segmentazione della rete).
*   Assicurati che la scheda sia alimentata e collegata alla rete.
*   Se l'indirizzo o la porta della scheda sono cambiati, aggiornali con **Riconfigura** (vedi [Cambiare i dati di connessione](setup.md#changing-the-connection-details-reconfigure)) invece di rimuovere l'integrazione.
*   Se il nome utente o la password di una scheda SmartLAN/G sono cambiati, Home Assistant chiede quelli attuali (vedi [Quando il PIN non viene più accettato](setup.md#reauthentication)); puoi anche inserirli con **Riconfigura** (vedi [Cambiare i dati di connessione](setup.md#changing-the-connection-details-reconfigure)).
*   **Centrale irraggiungibile a lungo:** Home Assistant mostra le entità come non disponibili e continua a riprovare; non c'è una riparazione, perché di solito si risolve da sé (alimentazione, rete, un'altra app sulla scheda). Se la scheda ha un nuovo indirizzo, inseriscilo con **Riconfigura**; **Cerca nella rete**, quando aggiungi una centrale, mostra le schede nella sottorete di Home Assistant con i loro indirizzi.

### La ricerca non trova nessuna scheda { #search-finds-no-board }

*   La ricerca raggiunge solo le schede nella stessa sottorete di Home Assistant (le schede rispondono solo sul proprio segmento di rete). Inserisci a mano una scheda in un'altra sottorete o VLAN.
*   La ricerca ascolta sulle porte UDP 5001 (SmartLAN/SI) e 7001 (SmartLAN/G) dell'host di Home Assistant; un altro programma che le usa, o un firewall, la impedisce.
*   Le schede già configurate non vengono elencate.

### SmartLAN/G: la risposta non è nel formato previsto { #smartlang-the-reply-was-not-in-the-expected-format }

La configurazione dice *"La scheda SmartLAN/G ha risposto, ma la risposta non è nel formato previsto"*. Controlla prima il nome utente e la password della scheda. Se sono corretti, probabilmente la tua scheda risponde in un modo che questa integrazione non gestisce ancora. Apri una issue su GitHub con il modello e il firmware della centrale, la versione della scheda e un [log di debug](#debug-log) di un tentativo di configurazione.

### L'app Inim non riesce a collegarsi in locale { #the-inim-app-cannot-connect-locally }

La scheda SmartLAN/SI accetta una sola connessione locale alla volta. Mentre Home Assistant legge la centrale agli intervalli di [Aggiornamento](options.md#polling), tiene aperta la connessione alla scheda, quindi nel frattempo l'app non riesce a collegarsi in locale. L'accesso remoto tramite Inim Cloud non ne risente.

Attiva **Modalità aggiornamento lento** nella pagina del dispositivo della centrale (vedi [Modalità aggiornamento lento](options.md#slow-polling-mode)). Home Assistant legge allora la centrale ogni 30 secondi per impostazione predefinita (**Intervallo di lettura in modalità aggiornamento lento**, in [Aggiornamento](options.md#polling)) e chiude la connessione dopo ogni lettura, così l'app, o il software dell'installatore, possono collegarsi nel frattempo. Mentre un'altra app è collegata, le entità non sono disponibili; mentre il software dell'installatore legge la programmazione della centrale, questo può durare circa un minuto. Se il software dell'installatore segnala un errore di connessione, riprova: la lettura di Home Assistant potrebbe aver occupato la scheda per un momento. La modalità si disattiva da sola dopo 60 minuti, se non imposti diversamente.

### Modalità programmazione { #programming-mode }

*   Qualcuno sta programmando la centrale da una tastiera, oppure la centrale sta ricaricando la sua configurazione. I comandi funzionano di nuovo al termine della programmazione; il sensore *Modalità programmazione* mostra quando.
*   La programmazione dal software dell'installatore su un PC non blocca i comandi. Per collegare il software dell'installatore attraverso la tua rete, attiva prima la [modalità aggiornamento lento](options.md#slow-polling-mode).

### La plancia non si è caricata { #the-dashboard-did-not-load }

La plancia mostra *Error loading the dashboard strategy: Error: Timeout waiting for strategy element ll-strategy-dashboard-inim-smartliving to be registered* (Home Assistant mostra questo messaggio in inglese). La pagina è stata aperta mentre Home Assistant si stava ancora avviando, prima che l'integrazione fosse pronta, quindi il browser non ha ricevuto la plancia. Ricarica la pagina quando Home Assistant ha finito di avviarsi. Un tablet a parete o l'app per smartphone possono ricaricare la pagina da soli durante un riavvio e mostrare questo messaggio: ricaricala di nuovo dopo il riavvio.

### Dopo una modifica alla programmazione della centrale { #after-the-panels-programming-was-changed }

Dopo una modifica alla sua programmazione, fatta con il software dell'installatore o da una tastiera, la centrale può smettere di rispondere per un breve periodo. Nel frattempo Home Assistant mostra le entità come non disponibili, e di nuovo come al solito quando la centrale risponde. Quando la centrale non ha risposto per un po', il log dice per quanto tempo.

L'integrazione controlla poi se la programmazione della centrale corrisponde ancora alla configurazione letta, e una riparazione dice cosa è cambiato (vedi [La programmazione della centrale è cambiata](#repair-configuration-changed)). Per prendere subito nuovi nomi, zone o scenari, usa **Rileggi la configurazione della centrale** (vedi [Configurazione](setup.md#re-reading-the-panel-configuration)).

### Comandi non eseguiti { #commands-not-carried-out }

*   Il messaggio di errore dice perché (vedi [Quando la centrale rifiuta un comando](#when-the-panel-refuses-a-command)).
*   Controlla che il PIN sia un PIN utente valido della centrale, con le aree che vuoi comandare. Un codice utente legato a un timer funziona solo mentre quel timer è attivo: l'attributo `timer` del sensore *Codice utente* lo indica, e il registro lo dice quando la centrale rifiuta un comando per un codice di questo tipo. La configurazione e **Riconfigura** rifiutano un PIN che non corrisponde a nessun codice utente. Quando il PIN salvato non corrisponde più a nessuno, Home Assistant chiede il PIN attuale (vedi [Quando il PIN non viene più accettato](setup.md#reauthentication)); puoi anche cambiarlo con **Riconfigura** (vedi [Cambiare i dati di connessione](setup.md#changing-the-connection-details-reconfigure)).
*   **L'inserimento viene rifiutato perché ci sono zone non pronte**: chiudi o escludi le zone che il messaggio elenca, oppure imposta **Quando le zone non sono pronte** su *Inserisci comunque e avvisa* (o usa `force: true` in un'azione). Vedi [Zone non pronte](actions-events.md#zones-not-ready).

### Utenti con restrizioni: codice dimenticato { #forgot-the-code }

Il codice non si può rileggere, solo sostituire: un amministratore apre le opzioni dell'integrazione, sceglie **Utenti con restrizioni** e digita due volte un nuovo codice.

### Troppi codici errati { #too-many-wrong-codes }

Dopo cinque codici errati di seguito, i codici di un [utente con restrizioni](options.md#restricted-users) sono rifiutati per 60 secondi, anche quello giusto (*Troppi codici errati*), e una notifica lo dice. Ogni altro codice errato fa ripartire un altro minuto; un codice giusto azzera il conteggio. Gli altri utenti non ne risentono. Un riavvio di Home Assistant o un ricaricamento dell'integrazione azzera il conteggio.

### Entità non disponibili per un momento { #entities-briefly-unavailable }

In alcune occasioni una scheda SmartLAN legge una richiesta e non risponde, mentre a una nuova connessione risponde subito. L'integrazione aspetta 3 secondi la risposta a una lettura, poi invia la lettura un'altra volta su una nuova connessione. Quella lettura arriva così con circa 3-4 secondi di ritardo e le entità restano disponibili; nel log non compare nulla sopra il livello debug. In un [log di debug](#debug-log) ogni lettura ripetuta compare come *No reply within 3 s; repeating the read on a new connection*, e il [report di sistema](system-report.md) le conta nelle sue statistiche di connessione (`reads_repeated_after_timeout`).

Le entità vengono ancora mostrate come non disponibili quando nemmeno la lettura ripetuta riceve risposta, o quando non si riesce ad aprire una connessione: la scheda è allora irraggiungibile e il log lo dice come sempre (vedi [Connessione impossibile](#cannot-connect)). Un comando non viene mai inviato due volte: se la sua conferma non arriva entro 5 secondi viene segnalato come non riuscito, e la lettura successiva mostra se la centrale lo ha eseguito. Il [report di sistema](system-report.md) (**Scarica la diagnostica**) mostra quante volte e per quanto tempo le entità sono state non disponibili dal caricamento dell'integrazione, e quale lettura non è riuscita: allegalo alla tua segnalazione se succede spesso.

### Entità mancanti o non aggiornate { #entities-missing-or-not-updating }

*   Controlla i log di Home Assistant (**Impostazioni** → **Sistema** → **Registri**) per gli errori dell'integrazione `inim_smartliving_alarm`.
*   Controlla gli intervalli nelle opzioni di [Aggiornamento](options.md#polling). Troppo brevi possono tenere occupata la scheda; troppo lunghi ritardano gli aggiornamenti. Il log dice quando la centrale non riesce a stare al passo.
*   Ricevono entità solo le voci selezionate: controlla le opzioni in **Aree, zone, scenari, uscite e termostati**.
*   Una zona viene elencata solo se il suo terminale è programmato come zona sulla centrale. Se hai cambiato la programmazione della centrale, usa prima **Rileggi la configurazione della centrale**.

??? note "Casi rari: nessun interruttore, nessun pulsante di scenario"

    Gli interruttori delle aree, delle zone e delle uscite vengono creati solo quando i dati della centrale salvati per le aree hanno i nomi, e i pulsanti degli scenari solo quando gli scenari hanno i nomi. Se mancano tutti, usa **Rileggi la configurazione della centrale**; il log dice quando mancano i nomi.

### Log di debug { #debug-log }

Per ottenere un log di debug, aggiungi questo a `configuration.yaml`, riavvia Home Assistant e ripeti quello che non ha funzionato:

```yaml
logger:
  logs:
    custom_components.inim_smartliving_alarm: debug
```

Il log mostra le richieste e le risposte; il PIN è nascosto, e il nome utente e la password della scheda non vengono mai registrati. Poi togli di nuovo queste righe.
