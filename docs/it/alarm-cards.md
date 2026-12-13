# Schede di allarme { #alarm-cards }

L'integrazione include quattro schede per le tue plance, per ciò che le schede di Home Assistant non sanno fare con questa centrale: ogni scenario con l'indicazione se ora può inserire, una modalità per ogni area inviata con un solo comando, una spunta *Inclusa* su ogni zona, e gli eventi della centrale con ogni dettaglio. La [plancia](dashboard.md) dell'integrazione è fatta con queste schede, e puoi aggiungerle a qualsiasi tua plancia. È l'integrazione stessa a caricarle: non c'è altro da installare.

![La scheda della centrale](images/cards-panel-light.webp#only-light){ width="800" }
![La scheda della centrale](images/cards-panel-dark.webp#only-dark){ width="800" }

Ogni inserimento o disinserimento dalle schede chiede prima conferma, e la domanda dice quali zone non sono pronte (vedi [La conferma prima di un comando](#asking-first)). Le schede seguono il tuo tema, chiaro o scuro, e la lingua del tuo profilo di Home Assistant, italiano o inglese.

## La scheda della centrale { #panel-card }

```yaml
type: custom:inim-smartliving-alarm-card
```

| Parte | Cosa mostra e cosa fa |
|---|---|
| In alto | lo stato del pannello di allarme, lo scenario attivo e le aree inserite |
| Scenari | un pulsante per ogni scenario che il tuo codice utente può eseguire, nell'ordine della centrale, con ciò che fa a ogni area. Quello attivo è evidenziato e segnato *Attivo*; uno che le zone non pronte bloccherebbero è segnato *Non pronto*, con i nomi delle zone. Un pulsante chiede conferma prima di attivare lo scenario |
| Zone non pronte | mentre un'area è disinserita: le zone che ne impedirebbero l'inserimento totale, con le loro aree; altrimenti *Ogni zona è pronta* |
| Guasti | *Nessun guasto*, oppure ogni guasto che la centrale segnala |
| Zone escluse | ogni zona esclusa, con *Includi*; quelle che Home Assistant ha escluso per inserire sono segnate *reinclusa al disinserimento* (vedi [Reincluse al disinserimento](actions-events.md#included-again-on-disarm)) |
| Sirene e chiamate | *Stop sirene e reset allarmi* e *Cancella coda telefonica*, che chiedono conferma prima dell'invio (vedi [Sirene e chiamate](entities.md#sirens-and-calls)) |
| Scenario personalizzato | chiuso all'inizio: una modalità per ogni area (*Nessuna modifica*, *Disinserita*, *Totale*, *Parziale*, *Immediata*), inviate insieme con un solo comando con *Invia a … aree*. Le zone non pronte per le tue scelte sono elencate mentre scegli, ognuna con la sua spunta *Inclusa* |

![Scenario personalizzato](images/cards-custom-light.webp#only-light){ width="800" }
![Scenario personalizzato](images/cards-custom-dark.webp#only-dark){ width="800" }

## La scheda dell'area { #area-card }

```yaml
type: custom:inim-smartliving-area-card
area: 1
```

Un'area: il suo nome e il suo stato, i segni *Allarme*, *Manomissione* e *Memoria allarmi* mentre sono attivi, e un pulsante per ogni modalità, con quella attuale evidenziata. Mentre l'area è disinserita, sotto i pulsanti sono indicate le zone che ne impedirebbero l'inserimento totale.

![La scheda dell'area](images/cards-area-light.webp#only-light){ width="400" }
![La scheda dell'area](images/cards-area-dark.webp#only-dark){ width="400" }

## La scheda delle zone { #zones-card }

```yaml
type: custom:inim-smartliving-zones-card
area: 1
```

Le zone di un'area (o quelle che elenchi con `zones`), ognuna con il suo stato e quando è cambiato l'ultima volta, e una spunta *Inclusa*: toglila per escludere la zona, rimettila per includerla di nuovo. Le zone aperte sono nel colore di avviso, quelle in manomissione o con una memoria allarmi nel colore di errore. La spunta è grigia per una zona che la centrale non può escludere, e per una che non è in nessuna delle aree del tuo codice utente. Quando la scheda è abbastanza larga, le zone sono su due colonne, dall'alto in basso e poi nella seconda colonna; su un telefono o in una sezione stretta, su una.

![La scheda delle zone](images/cards-zones-light.webp#only-light){ width="800" }
![La scheda delle zone](images/cards-zones-dark.webp#only-dark){ width="800" }

## La scheda degli eventi { #events-card }

```yaml
type: custom:inim-smartliving-events-card
```

Il [registro eventi](entities.md#sensors) per giorno, dal più recente: ora, evento, dove, chi e come. I filtri in alto mostrano un gruppo alla volta (*Allarmi*, *Manomissioni*, *Guasti*, *Inserimenti*, *Esclusioni*, *Accessi*); la scheda parte ogni volta da *Tutti*. Gli eventi terminati sono in grigio.

Gli eventi sono divisi in pagine, 10 alla volta per impostazione predefinita: le frecce in basso passano agli eventi meno recenti e più recenti, accanto a quali eventi sono mostrati (*11–20 di 48*). Scegli 10, 25, 50 o 100 in *Per pagina*: la scelta resta in questo browser per questa scheda, e non cambia la plancia. Scegliere un gruppo riporta alla pagina più recente.

![La scheda degli eventi](images/cards-events-light.webp#only-light){ width="800" }
![La scheda degli eventi](images/cards-events-dark.webp#only-dark){ width="800" }

Seleziona un evento per ogni dettaglio: la data e l'ora al secondo, il suo gruppo, le aree, la zona, lo scenario, chi (un codice utente o una chiave), dove (una tastiera, un lettore), come, e se è iniziato o terminato. *Dettagli tecnici* si apre e mostra il tipo di evento, il suo codice e i dati grezzi; *Più recente* e *Meno recente* scorrono gli eventi mostrati.

![I dettagli di un evento](images/cards-event-details-light.webp#only-light){ width="500" }
![I dettagli di un evento](images/cards-event-details-dark.webp#only-dark){ width="500" }

## La conferma prima di un comando { #asking-first }

Prima di inviare un comando la scheda chiede conferma, e chiede alla centrale quali zone non sono pronte per quel preciso comando:

![La domanda prima di inserire](images/cards-confirmation-light.webp#only-light){ width="500" }
![La domanda prima di inserire](images/cards-confirmation-dark.webp#only-dark){ width="500" }

| Cosa | La domanda | Pulsanti |
|---|---|---|
| Disinserimento | quali aree, e il loro stato attuale | *Annulla*, *Disinserisci* |
| Inserimento, ogni zona pronta | quali aree e in quale modalità, o cosa fa lo scenario | *Annulla*, *Inserisci* (o *Attiva*, *Invia*) |
| Inserimento, zone non pronte | ogni zona con la sua area, il suo stato e cosa le fa *Inserisci con esclusione* | *Annulla*, *Inserisci comunque*, *Inserisci con esclusione* |
| *Stop sirene e reset allarmi*, *Cancella coda telefonica* | la domanda del pulsante | *Annulla*, *Ferma sirene* (o *Cancella*) |

*   **Inserisci comunque** invia il comando con le zone come sono (il campo `force` delle azioni). La centrale può comunque rifiutare, se è impostata per non consentire l'inserimento con zone non pronte.
*   **Inserisci con esclusione** esclude le zone non pronte, poi inserisce (vedi [Inserisci con esclusione](actions-events.md#arm-with-bypass)): le zone ritardate, ritardate visualizzabili e di percorso restano come sono, e Home Assistant reinclude le zone escluse quando una delle loro aree viene disinserita, ovunque venga disinserita. È in grigio, con il motivo, quando una zona non può essere esclusa o non è in nessuna delle aree del tuo codice utente, quando non sono pronte solo zone ritardate, e quando una zona ritardata è in un'area inserita in modalità **immediata**: la modalità immediata non ha tempo di uscita, quindi quella zona bloccherebbe l'inserimento.

Il comando controlla di nuovo le zone quando viene inviato. Se la centrale rifiuta, la scheda mostra il motivo dato dalla centrale e lascia aperta la domanda.

## Utenti con restrizioni { #restricted-users }

Un utente scelto in [Utenti con restrizioni](options.md#restricted-users) nelle opzioni, per esempio quello di un tablet a parete, digita un codice nella domanda prima di disinserire, di *Stop sirene e reset allarmi*, di uno scenario che attiva un'uscita e, se lo hai scelto, prima di inserire. Un codice di cifre ha un tastierino; qualsiasi altro, un campo password. I pulsanti aspettano finché non viene digitato qualcosa.

*   **Escludere una zona** la cui area è inserita chiede anche questo (*Escludere Porta d'ingresso?*), con il codice. Includere una zona, escluderne una in un'area disinserita e *Cancella coda telefonica* non chiedono altro.
*   **Codice errato**: la domanda resta aperta e lo dice. Dopo cinque codici errati di seguito, quell'utente aspetta un minuto.
*   Il codice viene inviato a Home Assistant con il comando, non viene conservato dalla scheda, e non è nei dati di un'azione.

Gli altri utenti vedono le schede come prima.

Per una tua plancia che vede un utente con restrizioni, lascia fuori interruttori delle aree, selettori della modalità di inserimento, pulsanti degli scenari e uscite: per quell'utente rifiutano (le uscite in entrambi i versi, perché a volte le sirene sono collegate a delle uscite). Crea una plancia a parte per l'utente del tablet, oppure mostra quelle schede solo agli altri utenti con la condizione di visibilità sull'utente di Home Assistant. La [plancia dell'integrazione](dashboard.md#restricted-users) lo fa da sola.

## Non pronto: una previsione { #not-ready-a-prediction }

I segni *Non pronto*, le zone non pronte nelle schede della centrale e dell'area e l'elenco di *Scenario personalizzato* sono calcolati da Home Assistant dagli stati che legge già: non costano letture alla centrale, e seguono le zone mentre si aprono e si chiudono. Sono una previsione della risposta della centrale. La domanda prima di un comando lo chiede alla centrale stessa; dove le due differiscono, la domanda mostra la risposta della centrale.

## Opzioni { #options }

| Opzione | Schede | Obbligatoria | Cosa fa |
|---|---|---|---|
| `entry_id` | tutte | con più centrali | la centrale, dalla sua voce di configurazione |
| `device_id` | tutte | con più centrali, al posto di `entry_id` | la centrale, dal suo dispositivo |
| `area` | area, zone | scheda dell'area; scheda delle zone senza `zones` | il numero dell'area |
| `zones` | zone | senza `area` | i numeri delle zone, per esempio `[1, 2, 54]` |
| `title` | zone | no | il titolo della scheda; per impostazione predefinita il nome dell'area |
| `entity` | eventi | no | un altro sensore del registro eventi |
| `page_size` | eventi | no | eventi per pagina finché non se ne sceglie un numero in *Per pagina*: 10 (predefinito), 25, 50 o 100 |

L'editor della scheda propone la centrale (con più centrali), l'area e gli eventi per pagina; le altre opzioni si impostano in YAML.

## Su un telefono { #on-a-phone }

Le schede si adattano alla larghezza di un telefono: gli eventi occupano due righe ciascuno, e le domande e i dettagli degli eventi riempiono lo schermo.

![La domanda su un telefono](images/cards-phone-light.webp#only-light){ width="300" }
![La domanda su un telefono](images/cards-phone-dark.webp#only-dark){ width="300" }
