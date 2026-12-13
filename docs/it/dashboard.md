# Plancia { #dashboard }

L'integrazione include una plancia che si costruisce da sola: il pannello di allarme, i tuoi scenari, aree, zone, uscite e termostati, e gli eventi della centrale, disposti in base a ciò che hai importato nelle [opzioni](options.md), con le [schede di allarme](alarm-cards.md) dell'integrazione. Segue l'integrazione: importa una zona o uno scenario nelle opzioni e la plancia lo mostra la volta successiva che la apri. Non ci sono ID delle entità da inserire né altro da installare: è l'integrazione stessa a caricare la plancia.

![La plancia su un computer](images/dashboard-desktop-light.webp#only-light){ width="800" }
![La plancia su un computer](images/dashboard-desktop-dark.webp#only-dark){ width="800" }

## Cosa mostra { #what-it-shows }

Ogni centrale ha una sua vista, divisa in sezioni:

| Sezione | Cosa mostra |
|---|---|
| In alto | la tensione di alimentazione, con il suo nome |
| Centrale | la [scheda della centrale](alarm-cards.md#panel-card), su tutta la larghezza: lo stato della centrale, un pulsante per ogni scenario segnato *Attivo* o *Non pronto*, le zone non pronte, i guasti, le zone escluse, *Stop sirene e reset allarmi* e *Cancella coda telefonica*, e *Scenario personalizzato* |
| Aree | una [scheda dell'area](alarm-cards.md#area-card) per ogni area importata: il suo stato, allarme, manomissione e memoria allarmi mentre sono attivi, e un pulsante per ogni modalità |
| Zone | le zone importate raggruppate per area, in [schede delle zone](alarm-cards.md#zones-card), su due colonne su uno schermo grande: ogni zona con il suo stato, quando è cambiato l'ultima volta, e la sua spunta *Inclusa*: toglila per escludere la zona, rimettila per includerla di nuovo |
| Uscite e clima | le uscite importate, comandate con un tocco (i dimmer con un cursore della luminosità), e i termostati delle tastiere che hai selezionato, con la loro temperatura |
| Eventi della centrale | la [scheda degli eventi](alarm-cards.md#events-card), su tutta la larghezza: il [registro eventi](entities.md#sensors) per giorno, 10 per pagina, con i filtri, e ogni dettaglio di un evento quando lo selezioni |

Ogni inserimento, disinserimento e scenario chiede prima conferma, e dice quali zone non sono pronte; vedi [Schede di allarme](alarm-cards.md) per ogni scheda e per *Inserisci con esclusione*. Le sezioni senza nulla da mostrare vengono omesse. Vengono omesse anche le entità disabilitate, e gli ID delle entità che hai rinominato vengono seguiti. Scenari, aree e zone hanno il nome che hanno sulla centrale; quelli senza nome sono indicati con il numero, per esempio *Scenario 3* o *Area 3*. Le schede delle uscite e dei termostati mostrano i nomi delle entità come li mostra Home Assistant altrove, senza il nome della centrale davanti (nelle versioni precedenti alla 2026.4, con il nome), e mantengono i nomi che hai dato alle entità. I titoli e le parole della plancia sono in italiano o in inglese, secondo la lingua del tuo profilo di Home Assistant.

Su un telefono le sezioni sono mostrate una sotto l'altra:

![La plancia su un telefono](images/dashboard-phone-light.webp#only-light){ width="300" }
![La plancia su un telefono](images/dashboard-phone-dark.webp#only-dark){ width="300" }

## Utenti con restrizioni { #restricted-users }

Per un utente scelto in [Utenti con restrizioni](options.md#restricted-users), per esempio quello di un tablet a parete, la plancia lascia fuori le uscite; i termostati restano, sotto *Clima*. Le [schede di allarme](alarm-cards.md#restricted-users) chiedono il codice a quell'utente. La plancia non ha interruttori delle aree, selettori della modalità di inserimento o pulsanti degli scenari, quindi nulla rifiuta. Una sezione con termostati e senza uscite si intitola *Clima* per tutti.

Una plancia di cui hai preso il controllo conserva le schede che aveva, uscite comprese: per il tablet, usa la plancia così com'è. Le altre plance che vede un utente con restrizioni non dovrebbero contenere interruttori delle aree, selettori della modalità di inserimento, pulsanti degli scenari o uscite.

## Aggiungere la plancia { #adding-the-dashboard }

=== "Home Assistant 2026.5 e successivi"

    1.  Vai in **Impostazioni** → **Plance** e seleziona **Aggiungi plancia**.
    2.  In **Plance della comunità**, scegli **Inim SmartLiving**.
    3.  Mantieni o cambia il titolo e l'icona, e seleziona **Crea**.

=== "Versioni precedenti"

    1.  Vai in **Impostazioni** → **Plance**, seleziona **Aggiungi plancia**, poi **Nuova plancia da zero**. Dalle un titolo e seleziona **Crea**.
    2.  Apri la nuova plancia, seleziona **Modifica la plancia** (la matita), poi **Editor di configurazione testuale** nel menu (⋮).
    3.  Sostituisci tutto con queste righe e salva:

        ```yaml
        strategy:
          type: custom:inim-smartliving
        ```

Se **Inim SmartLiving** non è nell'elenco subito dopo aver aggiunto l'integrazione, ricarica la pagina nel browser: il browser riceve la plancia quando carica Home Assistant. Se la plancia dice che è scaduto il tempo di attesa della strategia, ricarica la pagina anche in questo caso: vedi [La plancia non si è caricata](troubleshooting.md#the-dashboard-did-not-load).

La plancia è nella barra laterale, per ogni utente di Home Assistant.

## Più centrali { #several-panels }

Con più centrali, la plancia ha una vista per ciascuna, in schede con il nome delle centrali. Per mostrare una sola centrale, apri la plancia, seleziona **Modifica la plancia** (la matita), scegli la centrale in **Centrale** e salva. Aggiungi così una plancia per ogni centrale per dare a ciascuna il suo posto nella barra laterale.

Nell'editor di configurazione testuale la centrale è la riga `entry_id`, l'ID della voce di configurazione della centrale:

```yaml
strategy:
  type: custom:inim-smartliving
  entry_id: your_config_entry_id
```

## Cambiare la disposizione { #changing-the-layout }

La plancia viene costruita di nuovo ogni volta che la apri, quindi le sue schede non si possono modificare così come sono. Per cambiarle, seleziona **Modifica la plancia** (la matita), poi **Assumi il controllo** nel menu (⋮): Home Assistant la trasforma in una plancia normale con le stesse schede, che puoi poi cambiare come vuoi.

!!! warning "Una plancia di cui hai assunto il controllo non segue più le opzioni"

    Gli elementi che importi in seguito non vengono aggiunti, e le schede degli elementi che rimuovi indicano che la loro entità non è stata trovata. Per ripartire dalle opzioni attuali, elimina quella plancia e aggiungi di nuovo la plancia Inim SmartLiving.
