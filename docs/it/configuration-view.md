# Vista della configurazione { #configuration-view }

La pagina **Inim SmartLiving** nella barra laterale mostra a colpo d'occhio la programmazione della tua centrale: aree, zone, scenari, uscite e dispositivi, come l'integrazione li ha letti dalla centrale, insieme a ciò che l'integrazione sa di loro. Mostra soltanto: non si può cambiare nulla, e quando la apri non viene letto nulla dalla centrale. I tuoi codici e gli altri [dati riservati](#private-data) sono in una scheda a parte, letti dalla centrale solo quando lo chiedi.

![La scheda Panoramica della vista della configurazione](images/config-view-overview-light.webp#only-light){ width="800" }
![La scheda Panoramica della vista della configurazione](images/config-view-overview-dark.webp#only-dark){ width="800" }

La pagina è nella barra laterale solo per gli amministratori di Home Assistant, finché almeno una centrale è configurata. Le sue parole seguono la lingua del tuo profilo di Home Assistant (italiano o inglese); aree, zone e le altre voci hanno il nome programmato sulla centrale, e una senza nome è mostrata con il suo numero, per esempio *Zona 3*.

## Cosa mostra { #what-it-shows }

| Scheda | Cosa mostra |
|---|---|
| Panoramica | la centrale: modello, firmware, scheda, quante aree, zone, scenari e uscite sono in uso sulla centrale e quanti ne hai importati, la dimensione del registro eventi; il tuo codice utente (quello del PIN): numero, nome, tipo, aree, uscite, timer e opzioni; le opzioni generali della centrale; l'integrazione: l'ultimo [controllo della configurazione](setup.md#re-reading-the-panel-configuration) e il prossimo, l'orologio della centrale, gli intervalli di aggiornamento e le riparazioni aperte |
| Aree | ogni area in uso: le sue zone, i tempi di uscita e di ingresso, il tempo di ingresso 2, il preavviso inserimento, il tempo di ronda, il timer e le opzioni |
| Zone | ogni zona in uso: area, tipo, bilanciamento, sensore, dove è collegata (la centrale, un'espansione o una tastiera) e il suo stato ora. Seleziona una zona per il resto: cicli di allarme, impulso di allarme o sensibilità inerziale, impulsi, il suo interruttore di esclusione (o perché non c'è), come la mostra Home Assistant, il suo terminale, se è importata e le sue opzioni |
| Scenari | ogni scenario in uso: cosa fa a ciascuna area, l'uscita che attiva, il suo pulsante in Home Assistant e le modalità del pannello di allarme associate nelle [opzioni](options.md) |
| Uscite | le uscite su terminale e O1-O3: il tipo (on/off, monostabile con il suo tempo, dimmer), se l'installatore le ha indicate come uscite domotiche, le opzioni, e se il tuo codice utente può comandarle |
| Dispositivi | le tastiere (e se il loro termostato è importato), i lettori, le espansioni (con le loro zone e uscite) e le sirene abilitati sulla centrale; le chiavi, i timer (con le aree che inseriscono e disinseriscono) e i numeri di telefono che hanno un nome, i numeri di telefono solo per nome; se è presente un modulo GSM o un modulo alimentatore |
| Dati riservati | i PIN, il codice installatore, i numeri di telefono, i numeri di serie delle chiavi e i dati di rete e le password della scheda SmartLAN, dopo che selezioni **Mostra** (vedi [Dati riservati](#private-data)) |

Un'area, una zona o uno scenario sono *in uso* quando la programmazione della centrale li usa (una zona in un'area, un'area con una di queste zone, uno scenario che cambia un'area) o quando li hai importati. La scheda Zone può mostrare le zone di una sola area: sceglila sopra la tabella.

![La scheda Zone, con una zona aperta](images/config-view-zones-light.webp#only-light){ width="800" }
![La scheda Zone, con una zona aperta](images/config-view-zones-dark.webp#only-dark){ width="800" }

Le righe con un'entità hanno un collegamento alla fine: apre la finestra dell'entità, come su una plancia. La colonna *Ora* della scheda Zone segue lo stato delle zone; tutto il resto è la programmazione come è stata letta.

## Dati riservati { #private-data }

La scheda **Dati riservati** è vuota finché non selezioni **Mostra**: l'integrazione legge allora i dati dalla centrale, in pochi secondi. La scheda mostra:

*   **Codici utente**: il nome e il PIN di ogni codice utente che ha un PIN, con un'indicazione su quello usato da Home Assistant.
*   **Codice installatore**: vedi [Trovare il codice installatore](#finding-the-installer-code).
*   **Numeri di telefono**: i numeri programmati sulla centrale, con i loro nomi.
*   **Chiavi**: il numero di serie di ogni chiave, come lo mostra il software dell'installatore, per esempio per trovare sulla centrale una chiave persa.
*   **Centrale e scheda**: il numero di serie della centrale (firmware 6) e ciò che la scheda SmartLAN dice di sé. Una scheda SmartLAN/SI dà il suo indirizzo MAC, le impostazioni di rete, il firmware, l'account del DNS dinamico e la password LAN, a meno che in quel momento la stia usando un'altra app. Una scheda SmartLAN/G dà solo la porta e il firmware, e solo quando Home Assistant è nella stessa rete della scheda.

Ciò che la tua centrale o la tua scheda non dà è indicato come *Non disponibile*: il codice installatore, i numeri di telefono e i numeri di serie delle chiavi richiedono il firmware della centrale 5.1 o successivo.

I dati vengono cancellati dalla pagina quando selezioni **Nascondi**, apri un'altra scheda, scegli un'altra centrale o lasci la pagina. Home Assistant non li memorizza, e l'integrazione non li scrive nel log.

!!! note "Quando i dati non si possono leggere"

    La scheda dice perché, e puoi riprovare:

    *   la centrale è in programmazione, o non ha risposto;
    *   il log di debug di Home Assistant stesso è attivo. Registra ogni messaggio inviato al browser, quindi i dati finirebbero nel log. Succede con `default: debug` sotto `logger:`, o con `homeassistant.components.websocket_api` a `debug`; il [log di debug](troubleshooting.md#debug-log) dell'integrazione non è un problema.

### Trovare il codice installatore { #finding-the-installer-code }

Se non hai il codice installatore della tua centrale, la pagina lo mostra (firmware della centrale 5.1 o successivo):

1.  Come amministratore, apri **Inim SmartLiving** nella barra laterale e seleziona la scheda **Dati riservati**.
2.  Seleziona **Mostra**. Il codice è sotto *Codice installatore*.

## Scaricare la pagina { #downloading-the-page }

**Scarica**, in cima alla pagina, salva la pagina della centrale in un file JSON: tutte le schede, in un file con il nome della centrale e la data.

I dati riservati sono nel file solo se sono sullo schermo quando selezioni **Scarica**. Da qualsiasi altra scheda, o prima di selezionare **Mostra**, il file non contiene nessun PIN, numero di telefono, numero di serie delle chiavi o password.

!!! warning "Tieni privato il file"

    Un file salvato mentre i dati riservati sono mostrati contiene tutti i PIN della tua centrale: non condividerlo, ed eliminalo quando non ti serve più. Per segnalare un problema, allega invece un [report di sistema](system-report.md).

## Dopo una modifica sulla centrale { #after-a-change-on-the-panel }

La pagina mostra la programmazione come l'integrazione l'ha letta l'ultima volta. Dopo una modifica sulla centrale (da una tastiera o dal software dell'installatore), rileggi la configurazione con **Rileggi la configurazione della centrale** (vedi [Rileggere la configurazione della centrale](setup.md#re-reading-the-panel-configuration)), poi apri di nuovo la pagina. Il controllo dell'integrazione ti avvisa con una riparazione quando la programmazione è cambiata.

Un valore indicato come *Non noto* è uno che la configurazione memorizzata non ha, per esempio dopo l'aggiornamento da una versione precedente: rileggere la configurazione lo completa.

## Più centrali { #several-panels }

Con più centrali, scegline una nell'elenco in cima alla pagina.

## Cosa non mostra { #what-it-does-not-show }

*   **Le aree delle tastiere e i programmi dei timer**: l'integrazione non li legge.
*   **Il registro eventi**: è nella [plancia](dashboard.md) e nel [sensore del registro eventi](entities.md#sensors).
