// Inim SmartLiving configuration page: a Home Assistant sidebar page.
//
// Shows each panel's programming as the integration stored it at the last
// configuration read, with what the integration knows about it. It asks the
// integration for it once when the page opens (the admins-only
// inim_smartliving_alarm/configuration websocket command): nothing is read
// from the panel. Only the "Now" column follows the entities' states.
// The Private data tab reads the codes, phone numbers, key serials and the
// board's passwords from the panel only when Show is selected (the
// admins-only inim_smartliving_alarm/private_data command), and drops them
// when the tab, the panel or the page is left. Download saves the page as a
// JSON file, with the private data only while it is shown.
// Plain JavaScript without a build step or imports; loaded by Home
// Assistant only when the page is opened.

export const WS_TYPE = "inim_smartliving_alarm/configuration";
export const PRIVATE_WS_TYPE = "inim_smartliving_alarm/private_data";
export const ELEMENT = "inim-smartliving-panel";
export const TABS = ["overview", "areas", "zones", "scenarios", "outputs", "devices", "private"];
export const PRIVATE_TAB = "private";
const DASH = "—";

// --------------------------------------------------------------- texts

export const TEXTS = {
  en: {
    title: "Inim SmartLiving",
    subtitle: "The panel's programming as last read by the integration",
    tabs: {
      overview: "Overview",
      areas: "Areas",
      zones: "Zones",
      scenarios: "Scenarios",
      outputs: "Outputs",
      devices: "Devices",
      private: "Private data",
    },
    panelPicker: "Panel",
    download: "Download",
    downloadHint:
      "Save this page as a JSON file. The private data is in it only while it is shown.",
    loading: "Loading…",
    noPanels:
      "No Inim SmartLiving panel is loaded. Add the integration, or check that it is set up, then open this page again.",
    error: "The configuration could not be loaded: {error}",
    openEntity: "Open {name}",
    // Overview
    panel: "Panel",
    model: "Model",
    firmware: "Firmware",
    board: "Board",
    onPanel: "On the panel",
    imported: "Imported",
    eventLog: "Event log",
    eventLogText: "{panel} on the panel · {kept} kept in Home Assistant",
    fallbackProfile: "read with the layout of another model",
    userCode: "Your user code",
    code: "Code",
    type: "Type",
    areas: "Areas",
    outputs: "Outputs",
    timer: "Timer",
    options: "Options",
    noTimer: "Not tied to a timer",
    remoteAccessOff: "Remote access off",
    userCodeUnknown:
      "Not known: read the panel configuration again to store your user code.",
    generalOptions: "General options",
    armingNotReady: "Arming with zones not ready",
    armingRefused: "Refused by the panel",
    armingAllowed: "Allowed (the panel does not refuse)",
    outputFault: "Output fault means",
    outputFaultDirty: "Dirty smoke detector",
    outputFaultPlain: "Output fault",
    integration: "Integration",
    configurationCheck: "Configuration check",
    checkNotRun: "Not run since Home Assistant started",
    nextCheck: "Next check",
    noCheckPlanned: "None planned",
    panelClock: "Panel clock",
    clockUnknown: "Not estimated yet: it needs new events from the panel",
    clockInStep: "In step with Home Assistant",
    clockBehind: "About {offset} behind Home Assistant",
    clockAhead: "About {offset} ahead of Home Assistant",
    clockUnsure: "(not sure yet)",
    days: "d",
    polling: "Polling",
    pollingOff: "Turned off in the entry's system options",
    slowPolling: "Slow polling mode: every {interval}",
    slowPollingUntil: "until {time}",
    repairs: "Repairs",
    noRepairs: "None open",
    notKnown: "Not known",
    yes: "Yes",
    no: "No",
    none: "None",
    notUsed: "Not used",
    // Areas
    area: "Area",
    exit: "Exit",
    entry: "Entry",
    entry2: "Entry 2",
    preArmWarning: "Pre-arm warning",
    patrol: "Patrol",
    // Zones
    zone: "Zone",
    all: "All",
    zonesHint: "Select a zone for all its settings",
    balancing: "Balancing",
    sensor: "Sensor",
    where: "Where wired",
    now: "Now",
    alarmCycles: "Alarm cycles",
    unlimited: "Unlimited",
    alarmPulse: "Alarm pulse",
    shockSensitivity: "Shock sensitivity",
    pulses: "Pulses",
    pulsesText: "{count} in {window}",
    bypassSwitch: "Bypass switch",
    shownAs: "Shown as",
    terminal: "Terminal",
    secondZone: "second zone",
    zoneImported: "Imported",
    otherZones: "No area",
    // Scenarios
    scenario: "Scenario",
    switches: "Switches",
    inHomeAssistant: "In Home Assistant",
    button: "Button",
    scenarioNote: "A dash leaves the area as it is.",
    siren: "Siren",
    // Outputs
    output: "Output",
    kind: "Kind",
    homeAutomation: "Home automation",
    maySwitch: "Your code may switch it",
    // Devices
    keypads: "Keypads",
    readers: "Readers",
    keys: "Keys",
    expanders: "Expanders",
    sirens: "Sirens",
    timers: "Timers",
    phoneNumbers: "Phone numbers",
    otherModules: "Other modules",
    keypad: "Keypad",
    reader: "Reader",
    key: "Key",
    expander: "Expander",
    timerItem: "Timer",
    phoneNumber: "Number",
    enabled: "Enabled",
    named: "Named",
    thermostatImported: "Thermostat imported",
    zonesOn: "Zones {zones}",
    outputsOn: "Outputs {outputs}",
    timerAreas: "Arms and disarms {areas}",
    timerCode: "Your user code works only while it is on",
    notInUse: "Not in use",
    nameOnly: "Number {number} · name only",
    gsmModule: "GSM module",
    powerModule: "Power module",
    enrolled: "Enrolled",
    notEnrolled: "Not enrolled",
    devicesUnknown:
      "Not known: read the panel configuration again to store the enabled devices.",
    nothing: "Nothing to show.",
    // Private data
    privateIntro:
      "The user codes with their PINs, the installer code, the phone numbers, the key serials and the board's passwords, read from the panel when you select Show. Home Assistant does not keep them: they are cleared when you leave this tab or this page.",
    privateShow: "Show",
    privateReadAgain: "Read again",
    privateHide: "Hide",
    privateReading: "Reading from the panel…",
    privateError: "The private data could not be read: {error}",
    privateFallback:
      "The panel is read with the layout of another model: these values may be wrong.",
    privateKeepSafe:
      "If you download this page now, the file holds these values: keep it private.",
    userCodes: "User codes",
    itemName: "Name",
    pin: "PIN",
    empty: "Empty",
    haCode: "Used by Home Assistant",
    codesWithoutPin: "No PIN: {numbers}",
    installerCode: "Installer code",
    notAvailable: "Not available",
    notAvailableModel: "Not available for this panel's model and firmware",
    phonesWithout: "No number: {numbers}",
    keysWithout: "No serial number: {numbers}",
    serial: "Serial number",
    panelAndBoard: "Panel and board",
    panelSerial: "Panel serial number",
    boardNoReply:
      "The board did not answer: Home Assistant may not be on its network, or another app is using it.",
    units: {
      area: ["area", "areas"],
      zone: ["zone", "zones"],
      scenario: ["scenario", "scenarios"],
      output: ["output", "outputs"],
      thermostat: ["thermostat", "thermostats"],
      event: ["event", "events"],
    },
    // Words of the command's keys
    words: {
      board: { smartlan_si: "SmartLAN/SI", smartlan_g: "SmartLAN/G" },
      codeType: { standard: "Standard", manager: "Manager", master: "Master" },
      codeOption: {
        main_user: "Main user",
        area_filter: "Area filter",
        text_menu: "Text menu",
        user_menu: "User menu",
        voice_guide: "Voice guide",
        remote_access: "Remote access",
        patrol: "Patrol",
        fixed_length: "Fixed length",
      },
      areaOption: {
        reset_alarm_memory_on_arming: "Reset alarm memory on arming",
        auto_arm_partial: "Auto-arm in partial mode",
        clear_call_queue_on_disarm: "Clear call queue on disarm",
      },
      zoneType: {
        instant: "Instant",
        delayed: "Delayed",
        viewable_delayed: "Delayed, shown",
        route: "Route",
        "24_hour": "24 hour",
        automation: "Home automation",
        arm: "Arm",
        disarm: "Disarm",
        switch: "Switch",
        arm_disarm: "Arm/disarm",
        patrol: "Patrol",
        emergency_exit_without_call: "Emergency exit, no call",
        emergency_exit: "Emergency exit",
      },
      balancing: {
        normally_open: "NO",
        normally_closed: "NC",
        single_eol: "Single EOL",
        double_eol: "Double EOL",
        double_zone: "Double zone",
        double_zone_eol: "Double zone EOL",
        personalized: "Custom",
      },
      sensor: { generic: "Generic", roller_blind: "Roller blind", shock: "Shock" },
      zoneOption: {
        interior: "Interior",
        autobypass: "Autobypass",
        unbypassable: "Unbypassable",
        chime: "Chime",
        test_programmed: "Test",
        autobypass_no_reinclude: "Autobypass, no reinclusion",
        no_arming_if_not_ready: "No arming if not ready",
        entry_time_2: "Entry time 2",
        last_exit_zone: "Last exit zone",
        reinclude_on_disarm: "Reinclude on disarm",
        hold_up: "Hold-up",
        fault_zone: "Fault zone",
      },
      where: { panel: "Panel board", expander: "Expander", keypad: "Keypad" },
      bypass: {
        unbypassable: "No (unbypassable)",
        not_imported: "No (zone not imported)",
        no_slot: "No (terminal not wired)",
        disabled: "No (switch disabled)",
      },
      action: {
        keep: DASH,
        total: "Away",
        partial: "Partial",
        instant: "Instant",
        disarm: "Disarm",
        unknown: "?",
      },
      noButton: {
        not_imported: "Not imported",
        user_code: "No button: changes none of your user code's areas",
        disabled: "Button disabled",
      },
      mode: {
        arm_away: "Arm away",
        arm_home: "Arm home",
        arm_night: "Arm night",
        arm_vacation: "Arm vacation",
        disarm: "Disarm",
      },
      outputKind: { on_off: "On/off", monostable: "Monostable", dimmer: "Dimmer" },
      outputOption: {
        normally_closed: "Normally closed",
        flashing: "Flashing",
        buzzer: "Buzzer",
        keep_on_restoral: "Keep on restoral",
        toggle: "Toggle",
      },
      checkResult: { same: "Unchanged", changed: "Changed", failed: "Failed" },
      checkTrigger: {
        setup: "at start",
        weekly: "weekly",
        programming_ended: "after programming mode",
        outage_ended: "after the panel was unreachable",
      },
      change: {
        names: "names",
        zones: "zones",
        scenarios: "scenarios",
        areas: "areas",
        outputs: "outputs",
        user_code: "user code",
        devices: "enabled devices",
        general_options: "general options",
        firmware: "firmware",
      },
      pollGroup: {
        zones: "Zones",
        areas: "areas",
        inclusion: "inclusion",
        events: "events",
        faults: "faults",
        thermostats: "thermostats",
      },
      issue: {
        unsupported_panel: "Panel without its own profile",
        configuration_changed: "Configuration changed",
        panel_clock: "Panel clock off",
        leftover_entities: "Entities left over",
        zones_still_bypassed: "Zones still bypassed after disarming",
        restricted_user_removed: "A restricted user was removed",
      },
      deviceClass: {
        battery: "Battery",
        battery_charging: "Charging",
        carbon_monoxide: "Carbon monoxide",
        cold: "Cold",
        connectivity: "Connectivity",
        door: "Door",
        garage_door: "Garage door",
        gas: "Gas",
        glass_break: "Glass break",
        heat: "Heat",
        light: "Light",
        lock: "Lock",
        moisture: "Moisture",
        motion: "Motion",
        moving: "Moving",
        occupancy: "Occupancy",
        opening: "Opening",
        plug: "Plug",
        power: "Power",
        presence: "Presence",
        problem: "Problem",
        running: "Running",
        safety: "Safety",
        smoke: "Smoke",
        sound: "Sound",
        tamper: "Tamper",
        update: "Update",
        vibration: "Vibration",
        window: "Window",
      },
      boardField: {
        mac: "MAC address",
        ip: "IP address",
        subnet_mask: "Subnet mask",
        gateway: "Gateway",
        dns: "DNS",
        port: "Port",
        board_firmware: "Board firmware",
        dynamic_dns_host: "Dynamic DNS host",
        dynamic_dns_user: "Dynamic DNS user name",
        dynamic_dns_password: "Dynamic DNS password",
        lan_password_enabled: "LAN password on",
        lan_password: "LAN password",
      },
      privateError: {
        private_data_unavailable:
          "The panel did not answer, so its private data was not read. Try again later.",
        private_data_programming:
          "The panel is in programming mode, so its private data was not read. Try again when programming has ended.",
        private_data_debug_log:
          "Home Assistant's debug log records every message sent to the browser, so the private data was not read. Set the log level of homeassistant.components.websocket_api to info, then try again.",
      },
    },
  },
  it: {
    title: "Inim SmartLiving",
    subtitle: "La programmazione della centrale come l'integrazione l'ha letta l'ultima volta",
    tabs: {
      overview: "Panoramica",
      areas: "Aree",
      zones: "Zone",
      scenarios: "Scenari",
      outputs: "Uscite",
      devices: "Dispositivi",
      private: "Dati riservati",
    },
    panelPicker: "Centrale",
    download: "Scarica",
    downloadHint:
      "Salva questa pagina in un file JSON. I dati riservati ci sono solo mentre sono mostrati.",
    loading: "Caricamento…",
    noPanels:
      "Nessuna centrale Inim SmartLiving è caricata. Aggiungi l'integrazione, o controlla che sia configurata, poi apri di nuovo questa pagina.",
    error: "Non è stato possibile caricare la configurazione: {error}",
    openEntity: "Apri {name}",
    panel: "Centrale",
    model: "Modello",
    firmware: "Firmware",
    board: "Scheda",
    onPanel: "Sulla centrale",
    imported: "Importati",
    eventLog: "Registro eventi",
    eventLogText: "{panel} sulla centrale · {kept} tenuti in Home Assistant",
    fallbackProfile: "letta con la struttura di un altro modello",
    userCode: "Il tuo codice utente",
    code: "Codice",
    type: "Tipo",
    areas: "Aree",
    outputs: "Uscite",
    timer: "Timer",
    options: "Opzioni",
    noTimer: "Non legato a un timer",
    remoteAccessOff: "Accesso remoto disattivato",
    userCodeUnknown:
      "Non noto: rileggi la configurazione della centrale per memorizzare il tuo codice utente.",
    generalOptions: "Opzioni generali",
    armingNotReady: "Inserimento con zone non pronte",
    armingRefused: "Rifiutato dalla centrale",
    armingAllowed: "Consentito (la centrale non lo rifiuta)",
    outputFault: "Il guasto uscita indica",
    outputFaultDirty: "Rivelatore di fumo sporco",
    outputFaultPlain: "Guasto uscita",
    integration: "Integrazione",
    configurationCheck: "Controllo della configurazione",
    checkNotRun: "Non eseguito dall'avvio di Home Assistant",
    nextCheck: "Prossimo controllo",
    noCheckPlanned: "Nessuno previsto",
    panelClock: "Orologio della centrale",
    clockUnknown: "Non ancora stimato: servono nuovi eventi dalla centrale",
    clockInStep: "Allineato a Home Assistant",
    clockBehind: "Circa {offset} indietro rispetto a Home Assistant",
    clockAhead: "Circa {offset} avanti rispetto a Home Assistant",
    clockUnsure: "(non ancora certo)",
    days: "g",
    polling: "Aggiornamento",
    pollingOff: "Disattivato nelle opzioni di sistema della voce",
    slowPolling: "Modalità aggiornamento lento: ogni {interval}",
    slowPollingUntil: "fino a {time}",
    repairs: "Riparazioni",
    noRepairs: "Nessuna aperta",
    notKnown: "Non noto",
    yes: "Sì",
    no: "No",
    none: "Nessuno",
    notUsed: "Non usato",
    area: "Area",
    exit: "Uscita",
    entry: "Ingresso",
    entry2: "Ingresso 2",
    preArmWarning: "Preavviso inserimento",
    patrol: "Ronda",
    zone: "Zona",
    all: "Tutte",
    zonesHint: "Seleziona una zona per vedere tutte le sue impostazioni",
    balancing: "Bilanciamento",
    sensor: "Sensore",
    where: "Collegata a",
    now: "Ora",
    alarmCycles: "Cicli di allarme",
    unlimited: "Illimitati",
    alarmPulse: "Impulso di allarme",
    shockSensitivity: "Sensibilità inerziale",
    pulses: "Impulsi",
    pulsesText: "{count} in {window}",
    bypassSwitch: "Interruttore di esclusione",
    shownAs: "Mostrata come",
    terminal: "Terminale",
    secondZone: "seconda zona",
    zoneImported: "Importata",
    otherZones: "Nessuna area",
    scenario: "Scenario",
    switches: "Attiva",
    inHomeAssistant: "In Home Assistant",
    button: "Pulsante",
    scenarioNote: "Un trattino lascia l'area com'è.",
    siren: "Sirena",
    output: "Uscita",
    kind: "Tipo",
    homeAutomation: "Domotica",
    maySwitch: "Il tuo codice può comandarla",
    keypads: "Tastiere",
    readers: "Lettori",
    keys: "Chiavi",
    expanders: "Espansioni",
    sirens: "Sirene",
    timers: "Timer",
    phoneNumbers: "Numeri di telefono",
    otherModules: "Altri moduli",
    keypad: "Tastiera",
    reader: "Lettore",
    key: "Chiave",
    expander: "Espansione",
    timerItem: "Timer",
    phoneNumber: "Numero",
    enabled: "Abilitato",
    named: "Con nome",
    thermostatImported: "Termostato importato",
    zonesOn: "Zone {zones}",
    outputsOn: "Uscite {outputs}",
    timerAreas: "Inserisce e disinserisce {areas}",
    timerCode: "Il tuo codice utente funziona solo mentre è attivo",
    notInUse: "Non usato",
    nameOnly: "Numero {number} · solo il nome",
    gsmModule: "Modulo GSM",
    powerModule: "Modulo alimentatore",
    enrolled: "Presente",
    notEnrolled: "Non presente",
    devicesUnknown:
      "Non noto: rileggi la configurazione della centrale per memorizzare i dispositivi abilitati.",
    nothing: "Niente da mostrare.",
    privateIntro:
      "I codici utente con i loro codici PIN, il codice installatore, i numeri di telefono, i numeri di serie delle chiavi e le password della scheda SmartLAN, letti dalla centrale quando selezioni Mostra. Home Assistant non li tiene: vengono cancellati quando apri un'altra scheda o lasci questa pagina.",
    privateShow: "Mostra",
    privateReadAgain: "Leggi di nuovo",
    privateHide: "Nascondi",
    privateReading: "Lettura dalla centrale…",
    privateError: "Non è stato possibile leggere i dati riservati: {error}",
    privateFallback:
      "La centrale è letta con la struttura di un altro modello: questi valori potrebbero essere sbagliati.",
    privateKeepSafe:
      "Se scarichi questa pagina ora, il file contiene questi valori: tienilo per te.",
    userCodes: "Codici utente",
    itemName: "Nome",
    pin: "Codice PIN",
    empty: "Vuoto",
    haCode: "Usato da Home Assistant",
    codesWithoutPin: "Senza codice PIN: {numbers}",
    installerCode: "Codice installatore",
    notAvailable: "Non disponibile",
    notAvailableModel: "Non disponibile per il modello e il firmware di questa centrale",
    phonesWithout: "Senza numero: {numbers}",
    keysWithout: "Senza numero di serie: {numbers}",
    serial: "Numero di serie",
    panelAndBoard: "Centrale e scheda",
    panelSerial: "Numero di serie della centrale",
    boardNoReply:
      "La scheda non ha risposto: Home Assistant potrebbe non essere sulla sua rete, o un'altra app la sta usando.",
    units: {
      area: ["area", "aree"],
      zone: ["zona", "zone"],
      scenario: ["scenario", "scenari"],
      output: ["uscita", "uscite"],
      thermostat: ["termostato", "termostati"],
      event: ["evento", "eventi"],
    },
    words: {
      board: { smartlan_si: "SmartLAN/SI", smartlan_g: "SmartLAN/G" },
      codeType: { standard: "Standard", manager: "Manager", master: "Master" },
      codeOption: {
        main_user: "Utente principale",
        area_filter: "Filtro aree",
        text_menu: "Menu testuale",
        user_menu: "Menu utente",
        voice_guide: "Guida vocale",
        remote_access: "Accesso remoto",
        patrol: "Ronda",
        fixed_length: "Lunghezza fissa",
      },
      areaOption: {
        reset_alarm_memory_on_arming: "Reset memorie allarmi all'inserimento",
        auto_arm_partial: "Autoinserimento parziale",
        clear_call_queue_on_disarm: "Cancella coda chiamate al disinserimento",
      },
      zoneType: {
        instant: "Istantanea",
        delayed: "Ritardata",
        viewable_delayed: "Ritardata, visualizzata",
        route: "Percorso",
        "24_hour": "24 ore",
        automation: "Domotica",
        arm: "Inserimento",
        disarm: "Disinserimento",
        switch: "Interruttore",
        arm_disarm: "Inserimento/disinserimento",
        patrol: "Ronda",
        emergency_exit_without_call: "Uscita di emergenza, senza chiamata",
        emergency_exit: "Uscita di emergenza",
      },
      balancing: {
        normally_open: "NA",
        normally_closed: "NC",
        single_eol: "Bilanciato",
        double_eol: "Doppio bilanciamento",
        double_zone: "Doppia zona",
        double_zone_eol: "Doppia zona bilanciata",
        personalized: "Personalizzato",
      },
      sensor: { generic: "Generico", roller_blind: "Tapparella", shock: "Inerziale" },
      zoneOption: {
        interior: "Interna",
        autobypass: "Autoesclusione",
        unbypassable: "Non escludibile",
        chime: "Campanello",
        test_programmed: "Test",
        autobypass_no_reinclude: "Autoesclusione senza reinclusione",
        no_arming_if_not_ready: "Non inserire se non pronta",
        entry_time_2: "Tempo di ingresso 2",
        last_exit_zone: "Ultima zona di uscita",
        reinclude_on_disarm: "Reinclusione al disinserimento",
        hold_up: "Rapina",
        fault_zone: "Zona di guasto",
      },
      where: { panel: "Centrale", expander: "Espansione", keypad: "Tastiera" },
      bypass: {
        unbypassable: "No (non escludibile)",
        not_imported: "No (zona non importata)",
        no_slot: "No (terminale non collegato)",
        disabled: "No (interruttore disabilitato)",
      },
      action: {
        keep: DASH,
        total: "Totale",
        partial: "Parziale",
        instant: "Immediata",
        disarm: "Disinserita",
        unknown: "?",
      },
      noButton: {
        not_imported: "Non importato",
        user_code: "Senza pulsante: non cambia nessuna area del tuo codice utente",
        disabled: "Pulsante disabilitato",
      },
      mode: {
        arm_away: "Attiva fuori casa",
        arm_home: "Attiva in casa",
        arm_night: "Attiva notte",
        arm_vacation: "Attiva in vacanza",
        disarm: "Disattiva",
      },
      outputKind: { on_off: "On/off", monostable: "Monostabile", dimmer: "Dimmer" },
      outputOption: {
        normally_closed: "Normalmente chiusa",
        flashing: "Lampeggiante",
        buzzer: "Buzzer",
        keep_on_restoral: "Mantieni al ripristino",
        toggle: "Commutazione",
      },
      checkResult: { same: "Invariata", changed: "Cambiata", failed: "Non riuscito" },
      checkTrigger: {
        setup: "all'avvio",
        weekly: "settimanale",
        programming_ended: "dopo la modalità programmazione",
        outage_ended: "dopo che la centrale non rispondeva",
      },
      change: {
        names: "nomi",
        zones: "zone",
        scenarios: "scenari",
        areas: "aree",
        outputs: "uscite",
        user_code: "codice utente",
        devices: "periferiche abilitate",
        general_options: "opzioni generali",
        firmware: "firmware",
      },
      pollGroup: {
        zones: "Zone",
        areas: "aree",
        inclusion: "inclusione",
        events: "eventi",
        faults: "guasti",
        thermostats: "termostati",
      },
      issue: {
        unsupported_panel: "Centrale senza un profilo proprio",
        configuration_changed: "Configurazione cambiata",
        panel_clock: "Orologio della centrale sbagliato",
        leftover_entities: "Entità rimaste",
        zones_still_bypassed: "Zone ancora escluse dopo il disinserimento",
        restricted_user_removed: "Un utente con restrizioni è stato rimosso",
      },
      deviceClass: {
        battery: "Batteria",
        battery_charging: "In carica",
        carbon_monoxide: "Monossido di carbonio",
        cold: "Freddo",
        connectivity: "Connettività",
        door: "Porta",
        garage_door: "Porta del garage",
        gas: "Gas",
        glass_break: "Rottura vetro",
        heat: "Calore",
        light: "Luce",
        lock: "Serratura",
        moisture: "Umidità",
        motion: "Movimento",
        moving: "In movimento",
        occupancy: "Occupazione",
        opening: "Apertura",
        plug: "Presa",
        power: "Alimentazione",
        presence: "Presenza",
        problem: "Problema",
        running: "In funzione",
        safety: "Sicurezza",
        smoke: "Fumo",
        sound: "Suono",
        tamper: "Manomissione",
        update: "Aggiornamento",
        vibration: "Vibrazione",
        window: "Finestra",
      },
      boardField: {
        mac: "Indirizzo MAC",
        ip: "Indirizzo IP",
        subnet_mask: "Subnet mask",
        gateway: "Gateway",
        dns: "DNS",
        port: "Porta",
        board_firmware: "Firmware della scheda",
        dynamic_dns_host: "Host del DNS dinamico",
        dynamic_dns_user: "Nome utente del DNS dinamico",
        dynamic_dns_password: "Password del DNS dinamico",
        lan_password_enabled: "Password LAN attiva",
        lan_password: "Password LAN",
      },
      privateError: {
        private_data_unavailable:
          "La centrale non ha risposto, quindi i suoi dati riservati non sono stati letti. Riprova più tardi.",
        private_data_programming:
          "La centrale è in programmazione, quindi i suoi dati riservati non sono stati letti. Riprova al termine della programmazione.",
        private_data_debug_log:
          "Il log di debug di Home Assistant registra ogni messaggio inviato al browser, quindi i dati riservati non sono stati letti. Imposta il livello di log di homeassistant.components.websocket_api su info, poi riprova.",
      },
    },
  },
};

/** The texts in a language ("it", "it-IT"); English for any other. */
export function texts(language) {
  const code = String(language || "en").toLowerCase().split("-")[0];
  return TEXTS[code] || TEXTS.en;
}

/** The word of a key the command returns; the key itself if it has none. */
export function word(t, group, key) {
  if (key === null || key === undefined) return DASH;
  const found = t.words[group]?.[key];
  return found === undefined ? String(key) : found;
}

function fill(text, values) {
  return text.replace(/\{(\w+)\}/g, (_, name) => String(values[name] ?? ""));
}

function count(t, n, unit) {
  const [one, many] = t.units[unit];
  return `${n} ${n === 1 ? one : many}`;
}

// ------------------------------------------------------- shared formats

/** A time ({value, unit}) as text; zero as "Not used". */
export function formatTime(time, t) {
  if (!time) return DASH;
  if (!time.value) return t.notUsed;
  return `${time.value} ${time.unit}`;
}

function formatSeconds(seconds) {
  if (seconds >= 60 && seconds % 60 === 0) return `${seconds / 60} min`;
  return `${Number(seconds.toFixed(1))} s`;
}

/** Numbers as short ranges: [5, 6, 7, 9] -> "5-7, 9". */
export function ranges(numbers) {
  const sorted = [...numbers].sort((a, b) => a - b);
  const parts = [];
  for (let i = 0; i < sorted.length; i += 1) {
    let j = i;
    while (j + 1 < sorted.length && sorted[j + 1] === sorted[j] + 1) j += 1;
    parts.push(j > i + 1 ? `${sorted[i]}-${sorted[j]}` : sorted.slice(i, j + 1).join(", "));
    i = j;
  }
  return parts.join(", ");
}

/** A date and time in the user's language and time zone (undefined: the
 * browser's); "" for none. */
export function formatDateTime(iso, language, timeZone) {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return String(iso);
  const options = { dateStyle: "medium", timeStyle: "short" };
  if (timeZone) options.timeZone = timeZone;
  try {
    return date.toLocaleString(language || "en", options);
  } catch {
    return date.toLocaleString(language || "en", { dateStyle: "medium", timeStyle: "short" });
  }
}

/** The time zone the user's profile asks for: the server's, or the
 * browser's (undefined). */
export function profileTimeZone(hass) {
  return hass?.locale?.time_zone === "server" ? hass?.config?.time_zone : undefined;
}

function yesNo(value, t) {
  if (value === null || value === undefined) return DASH;
  return value ? t.yes : t.no;
}

function areaName(panel, number, t) {
  const area = panel.areas.find((item) => item.number === number);
  return area?.label || `${t.area} ${number}`;
}

function outputName(output, t) {
  if (output.label) return output.label;
  return output.fixed ? `O${output.fixed}` : `${t.output} ${output.number}`;
}

function outputNumber(output) {
  return output.fixed ? `O${output.fixed}` : `T${output.number}`;
}

function whereText(where, t) {
  if (!where) return DASH;
  if (where.board === "panel") return word(t, "where", "panel");
  return where.label || `${word(t, "where", where.board)} ${where.device}`;
}

// ------------------------------------------------------------- the tabs
//
// Each function turns one panel of the command's reply into what a tab
// shows: plain values and texts, no DOM.

/** The Overview tab: four cards of [label, value] rows (chips as lists). */
export function overviewCards(panel, t, language, timeZone) {
  const info = panel.panel;
  const programmed = info.programmed;
  const imported = info.imported;
  const model = info.model ? `SmartLiving ${info.model}` : DASH;
  const panelCard = {
    key: "panel",
    title: t.panel,
    rows: [
      [t.model, info.supported ? model : `${model} (${t.fallbackProfile})`],
      [t.firmware, info.firmware || DASH],
      [t.board, word(t, "board", info.board)],
      [
        t.onPanel,
        [
          count(t, programmed.areas, "area"),
          count(t, programmed.zones, "zone"),
          count(t, programmed.scenarios, "scenario"),
          count(t, programmed.outputs, "output") +
            (programmed.fixed_outputs ? " + O1-O3" : ""),
        ].join(" · "),
      ],
      [
        t.imported,
        [
          count(t, imported.areas, "area"),
          count(t, imported.zones, "zone"),
          count(t, imported.scenarios, "scenario"),
          count(t, imported.outputs, "output"),
          count(t, imported.thermostats, "thermostat"),
        ].join(" · "),
      ],
      [
        t.eventLog,
        fill(t.eventLogText, {
          panel:
            info.event_log.panel === null ? DASH : count(t, info.event_log.panel, "event"),
          kept: info.event_log.kept,
        }),
      ],
    ],
  };

  const code = panel.user_code;
  const codeCard = { key: "user_code", title: t.userCode, rows: [] };
  if (!code) {
    codeCard.note = t.userCodeUnknown;
  } else {
    const outputs = panel.outputs.filter((item) => code.outputs.includes(item.number));
    const chips = code.options.map((key) => ({ text: word(t, "codeOption", key) }));
    if (!code.options.includes("remote_access")) chips.push({ text: t.remoteAccessOff });
    codeCard.rows = [
      [
        t.code,
        code.number
          ? [code.number, code.label].filter(Boolean).join(" · ")
          : code.label || DASH,
      ],
      [t.type, word(t, "codeType", code.type)],
      [t.areas, code.areas.map((n) => areaName(panel, n, t)).join(", ") || t.none],
      [t.outputs, outputs.map((item) => outputName(item, t)).join(", ") || t.none],
      [t.timer, code.timer ? code.timer.label || `${t.timerItem} ${code.timer.number}` : t.noTimer],
      [t.options, chips],
    ];
  }

  const general = panel.general_options;
  const refuses = general.refuses_arming_with_zones_not_ready;
  const dirty = general.output_fault_is_dirty_detector;
  const generalCard = {
    key: "general_options",
    title: t.generalOptions,
    rows: [
      [
        t.armingNotReady,
        refuses === null ? t.notKnown : refuses ? t.armingRefused : t.armingAllowed,
      ],
      [
        t.outputFault,
        dirty === null ? t.notKnown : dirty ? t.outputFaultDirty : t.outputFaultPlain,
      ],
    ],
  };

  const integration = panel.integration;
  const check = integration.configuration_check;
  let checkValue = t.checkNotRun;
  if (check) {
    const tone = { same: "ok", changed: "warn", failed: "warn" }[check.result] || "";
    const details = [formatDateTime(check.time, language, timeZone), word(t, "checkTrigger", check.trigger)];
    if (check.changed?.length) {
      details.push(check.changed.map((key) => word(t, "change", key)).join(", "));
    }
    checkValue = [{ text: word(t, "checkResult", check.result), tone }, details.join(" · ")];
  }
  const repairs = integration.repairs.length
    ? integration.repairs.map((item) => ({ text: word(t, "issue", item.issue), tone: "warn" }))
    : t.noRepairs;
  const integrationCard = {
    key: "integration",
    title: t.integration,
    rows: [
      [t.configurationCheck, checkValue],
      [
        t.nextCheck,
        integration.next_check
          ? formatDateTime(integration.next_check, language, timeZone)
          : t.noCheckPlanned,
      ],
      [t.panelClock, clockText(integration.panel_clock, t)],
      [t.polling, pollingText(integration.polling, t, language, timeZone)],
      [t.repairs, repairs],
    ],
  };
  return [panelCard, codeCard, generalCard, integrationCard];
}

/** A clock offset's size: "40 s", "12 min", "1 h 03 min", "23 d 12 h". */
export function offsetText(seconds, t) {
  const whole = Math.round(Math.abs(seconds));
  if (whole < 60) return `${whole} s`;
  const minutes = Math.round(whole / 60);
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} h ${String(minutes % 60).padStart(2, "0")} min`;
  return `${Math.floor(hours / 24)} ${t.days} ${hours % 24} h`;
}

/** The panel clock's offset in words. */
export function clockText(clock, t) {
  if (!clock) return t.clockUnknown;
  const offset = clock.offset_s;
  let text;
  if (Math.abs(offset) < 1) text = t.clockInStep;
  else {
    text = fill(offset > 0 ? t.clockBehind : t.clockAhead, { offset: offsetText(offset, t) });
  }
  return clock.verdict === "unknown" ? `${text} ${t.clockUnsure}` : text;
}

/** The polling intervals in words. */
export function pollingText(polling, t, language, timeZone) {
  if (!polling) return DASH;
  if (polling.turned_off) return t.pollingOff;
  if (polling.slow_polling) {
    const text = fill(t.slowPolling, { interval: formatSeconds(polling.slow_interval) });
    return polling.slow_polling_until
      ? `${text} ${fill(t.slowPollingUntil, {
          time: formatDateTime(polling.slow_polling_until, language, timeZone),
        })}`
      : text;
  }
  return Object.entries(polling.intervals)
    .map(([group, seconds]) => `${word(t, "pollGroup", group)} ${formatSeconds(seconds)}`)
    .join(" · ");
}

/** The Areas tab's rows. */
export function areaRows(panel, t) {
  return panel.areas.map((area) => ({
    number: area.number,
    name: area.label || `${t.area} ${area.number}`,
    zones: count(t, area.zones, "zone"),
    exit: formatTime(area.exit_time, t),
    entry: formatTime(area.entry_time, t),
    entry2: area.entry_time_2 === null ? t.notUsed : formatTime(area.entry_time_2, t),
    preArmWarning: formatTime(area.pre_arm_warning, t),
    patrol: formatTime(area.patrol, t),
    timer:
      area.timer === undefined
        ? DASH
        : area.timer
          ? area.timer.label || `${t.timerItem} ${area.timer.number}`
          : t.none,
    options: (area.options || []).map((key) => word(t, "areaOption", key)),
    entity: area.entity,
  }));
}

/** The area filter of the Zones tab: the areas that have zones, then the
 * zones without an area (key 0) if any. */
export function zoneFilters(panel, t) {
  const used = new Set(panel.zones.flatMap((zone) => zone.areas));
  const filters = [{ key: null, label: t.all }];
  for (const area of panel.areas) {
    if (used.has(area.number)) {
      filters.push({ key: area.number, label: area.label || `${t.area} ${area.number}` });
    }
  }
  if (panel.zones.some((zone) => !zone.areas.length)) {
    filters.push({ key: 0, label: t.otherZones });
  }
  return filters;
}

/** The Zones tab's rows, of one area (null: all; 0: zones without one). */
export function zoneRows(panel, t, area = null) {
  return panel.zones
    .filter((zone) =>
      area === null ? true : area === 0 ? !zone.areas.length : zone.areas.includes(area),
    )
    .map((zone) => {
      const details = [
        [t.alarmCycles, zone.alarm_cycles === null ? t.unlimited : zone.alarm_cycles ?? DASH],
      ];
      if (zone.shock_sensitivity !== null && zone.shock_sensitivity !== undefined) {
        details.push([t.shockSensitivity, String(zone.shock_sensitivity)]);
      } else if (zone.pulse_duration) {
        details.push([t.alarmPulse, `${zone.pulse_duration.value} ${zone.pulse_duration.unit}`]);
      }
      if (zone.pulse_window) {
        details.push([
          t.pulses,
          fill(t.pulsesText, {
            count: zone.pulse_count,
            window: `${zone.pulse_window.value} ${zone.pulse_window.unit}`,
          }),
        ]);
      }
      const bypass = zone.bypass;
      details.push([
        t.bypassSwitch,
        bypass.reason ? word(t, "bypass", bypass.reason) : t.yes,
      ]);
      details.push([t.shownAs, zone.shown_as ? word(t, "deviceClass", zone.shown_as) : DASH]);
      if (zone.where) {
        const terminal = `T${zone.where.terminal}`;
        details.push([t.terminal, zone.second_zone ? `${terminal} (${t.secondZone})` : terminal]);
      }
      details.push([t.zoneImported, yesNo(zone.imported, t)]);
      return {
        number: zone.number,
        name: zone.label || `${t.zone} ${zone.number}`,
        area: zone.areas.map((n) => areaName(panel, n, t)).join(", ") || DASH,
        type: zone.type === undefined ? DASH : word(t, "zoneType", zone.type),
        balancing: zone.balancing === undefined ? DASH : word(t, "balancing", zone.balancing),
        sensor: zone.sensor === undefined ? DASH : word(t, "sensor", zone.sensor),
        where: whereText(zone.where, t),
        entity: zone.entity,
        details,
        options: (zone.options || []).map((key) => word(t, "zoneOption", key)),
      };
    });
}

/** The Scenarios tab: the area columns and the rows. */
export function scenarioTable(panel, t) {
  const columns = panel.areas.map((area) => ({
    number: area.number,
    label: area.label || `${t.area} ${area.number}`,
  }));
  const rows = panel.scenarios.map((scenario) => {
    const cells = columns.map((column) => {
      const action = scenario.actions[String(column.number)] || "keep";
      return { text: word(t, "action", action), on: action !== "keep" && action !== "disarm" };
    });
    let output = DASH;
    const ref = scenario.output;
    if (ref?.kind === "siren") output = t.siren;
    else if (ref) {
      const item = panel.outputs.find((found) => found.number === ref.number);
      output = item ? outputName(item, t) : ref.label || `${t.output} ${ref.number}`;
    }
    const parts = [
      scenario.no_button ? word(t, "noButton", scenario.no_button) : t.button,
      ...scenario.modes.map((key) => word(t, "mode", key)),
    ];
    return {
      number: scenario.number,
      name: scenario.label || `${t.scenario} ${scenario.number}`,
      cells,
      output,
      homeAssistant: parts.join(" · "),
      entity: scenario.button || scenario.active,
    };
  });
  return { columns, rows };
}

/** The Outputs tab's rows. */
export function outputRows(panel, t) {
  return panel.outputs.map((output) => {
    let kind = word(t, "outputKind", output.kind);
    if (output.monostable_time) {
      kind += `, ${output.monostable_time.value} ${output.monostable_time.unit}`;
    }
    return {
      number: outputNumber(output),
      name: outputName(output, t),
      kind,
      homeAutomation: yesNo(output.home_automation, t),
      options: output.options.map((key) => word(t, "outputOption", key)),
      maySwitch: yesNo(output.may_switch, t),
      entity: output.entity,
    };
  });
}

/** The Devices tab: one card per kind of device, [name, detail] items. */
export function deviceCards(panel, t) {
  const devices = panel.devices;
  const named = (item, fallback) => item.label || `${fallback} ${item.number}`;
  const cards = [
    {
      key: "keypads",
      title: t.keypads,
      items: devices.keypads.map((item) => ({
        name: named(item, t.keypad),
        detail: [
          item.thermostat_imported ? t.thermostatImported : t.enabled,
          item.zones.length ? fill(t.zonesOn, { zones: ranges(item.zones) }) : "",
        ]
          .filter(Boolean)
          .join(" · "),
        entity: item.thermostat,
      })),
    },
    {
      key: "readers",
      title: t.readers,
      items: devices.readers.map((item) => ({ name: named(item, t.reader), detail: t.enabled })),
    },
    {
      key: "keys",
      title: t.keys,
      items: devices.keys.map((item) => ({ name: named(item, t.key), detail: t.named })),
    },
    {
      key: "expanders",
      title: t.expanders,
      items: devices.expanders.map((item) => ({
        name: named(item, t.expander),
        detail:
          [
            item.zones.length ? fill(t.zonesOn, { zones: ranges(item.zones) }) : "",
            item.outputs.length
              ? fill(t.outputsOn, {
                  outputs: item.outputs.map((n) => `T${n}`).join(", "),
                })
              : "",
          ]
            .filter(Boolean)
            .join(" · ") || t.enabled,
      })),
    },
    {
      key: "sirens",
      title: t.sirens,
      items: devices.sirens.map((item) => ({ name: named(item, t.siren), detail: t.enabled })),
    },
    {
      key: "timers",
      title: t.timers,
      items: devices.timers.map((item) => ({
        name: named(item, t.timerItem),
        detail:
          [
            item.areas.length
              ? fill(t.timerAreas, {
                  areas: item.areas.map((n) => areaName(panel, n, t)).join(", "),
                })
              : "",
            item.user_code ? t.timerCode : "",
          ]
            .filter(Boolean)
            .join(" · ") || t.notInUse,
      })),
    },
    {
      key: "phone_numbers",
      title: t.phoneNumbers,
      items: devices.phone_numbers.map((item) => ({
        name: item.label,
        detail: fill(t.nameOnly, { number: item.number }),
      })),
    },
    {
      key: "modules",
      title: t.otherModules,
      items: [
        [t.gsmModule, devices.modules.gsm],
        [t.powerModule, devices.modules.power],
      ].map(([name, on]) => ({
        name,
        detail: on === null ? t.notKnown : on ? t.enrolled : t.notEnrolled,
      })),
    },
  ];
  if (!devices.known) {
    for (const card of cards) {
      if (["keypads", "readers", "expanders", "sirens"].includes(card.key)) {
        card.note = t.devicesUnknown;
      }
    }
  }
  return cards;
}

/** The "Now" text of an entity and whether it is active. */
export function nowState(hass, entityId) {
  const state = entityId ? hass?.states?.[entityId] : undefined;
  if (!state) return { text: DASH, active: false };
  const text =
    typeof hass.formatEntityState === "function" ? hass.formatEntityState(state) : state.state;
  return { text, active: state.state === "on" };
}

// ----------------------------------------------------- the private data

/** The Private data tab: cards of rows, from the private_data command's
 * reply. Only the items with a value are listed; the others are named by
 * their numbers in a note. A list the panel's model and firmware do not
 * have (null) is "not available". */
export function privateCards(data, panel, t) {
  const named = (item, fallback) => item.label || `${fallback} ${item.number}`;
  const listCard = (key, title, items, valueKey, nameWord, valueTitle, without, chips) => {
    const card = { key, title, columns: ["#", t.itemName, valueTitle], rows: [] };
    if (!items) {
      card.note = t.notAvailableModel;
      return card;
    }
    const missing = [];
    for (const item of items) {
      if (item[valueKey] === null || item[valueKey] === undefined) {
        missing.push(item.number);
        continue;
      }
      card.rows.push({
        number: item.number,
        name: named(item, nameWord),
        value: item[valueKey],
        chips: chips ? chips(item) : [],
      });
    }
    if (missing.length) card.note = fill(without, { numbers: ranges(missing) });
    return card;
  };
  const haCode = panel?.user_code?.number;
  const codes = listCard(
    "user_codes",
    t.userCodes,
    data.user_codes,
    "pin",
    t.code,
    t.pin,
    t.codesWithoutPin,
    (item) => (item.number === haCode ? [{ text: t.haCode, tone: "on" }] : []),
  );
  let installer = t.notAvailableModel;
  if (data.installer_code) installer = data.installer_code.pin ?? t.empty;
  const installerCard = { key: "installer_code", title: t.installerCode, rows: [[t.code, installer]] };
  const phones = listCard(
    "phone_numbers",
    t.phoneNumbers,
    data.phone_numbers,
    "phone",
    t.phoneNumber,
    t.phoneNumber,
    t.phonesWithout,
  );
  const keys = listCard("keys", t.keys, data.keys, "serial", t.key, t.serial, t.keysWithout);
  const board = data.board || {};
  const rows = [
    [t.panelSerial, data.panel_serial ?? t.notAvailable],
    [t.board, word(t, "board", board.type)],
  ];
  const boardCard = { key: "board", title: t.panelAndBoard, rows };
  if (board.fields) {
    for (const [field, found] of Object.entries(board.fields)) {
      let shown = found;
      if (found === null || found === undefined) shown = t.notAvailable;
      else if (found === "") shown = t.empty;
      else if (typeof found === "boolean") shown = found ? t.yes : t.no;
      rows.push([word(t, "boardField", field), String(shown)]);
    }
  } else {
    boardCard.note = t.boardNoReply;
  }
  return { fallback: Boolean(data.fallback), cards: [codes, installerCard, phones, keys, boardCard] };
}

/** A failed read's text: the page's own for the integration's errors. */
export function privateErrorText(err, t) {
  const own = t.words.privateError[err?.translation_key];
  if (own) return own;
  return fill(t.privateError, { error: err?.message || String(err) });
}

/** The private data of one read at a time, for the panel it was read for.
 *
 * clear() drops it, and makes a read still running drop its reply when it
 * comes: the page clears it when the tab, the panel or the page is left. */
export class PrivateData {
  constructor() {
    this._read = 0;
    this.clear();
  }

  /** A read starts for a panel: what was shown goes; its token. */
  start(entryId) {
    this.clear();
    this.entryId = entryId;
    this.loading = true;
    return this._read;
  }

  /** The reply of a read; kept only if it is the latest read's. */
  finish(token, data) {
    if (token !== this._read) return false;
    this.data = data;
    this.loading = false;
    return true;
  }

  /** A read failed; the error is kept only if it is the latest read's. */
  fail(token, error) {
    if (token !== this._read) return false;
    this.error = error;
    this.loading = false;
    return true;
  }

  clear() {
    this._read += 1;
    this.entryId = null;
    this.data = null;
    this.error = null;
    this.loading = false;
  }

  /** The data shown for a panel; null when none is. */
  shown(entryId) {
    return this.data && this.entryId === entryId ? this.data : null;
  }
}

/** The content of a download: the panel's page, and its private data only
 * when given (it is on screen). */
export function downloadContent(panel, shown, now = new Date()) {
  const content = { created: now.toISOString(), configuration: panel };
  if (shown) content.private_data = shown;
  return content;
}

/** A download's file name, with the panel's name and the local date. */
export function downloadFileName(panel, now = new Date()) {
  const slug =
    String(panel?.title || "")
      .normalize("NFKD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "") || "panel";
  const pad = (n) => String(n).padStart(2, "0");
  const date = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
  return `inim-smartliving-${slug}-${date}.json`;
}

// ------------------------------------------------------------ the page

const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ESCAPES[c]);
}

function chip(item) {
  const tone = item.tone ? ` ${item.tone}` : "";
  return `<span class="chip${tone}">${esc(item.text)}</span>`;
}

function value(content) {
  if (Array.isArray(content)) {
    return content
      .map((part) => (typeof part === "string" ? ` ${esc(part)}` : chip(part)))
      .join("");
  }
  return esc(content);
}

const STYLE = `
:host {
  display: block;
  min-height: 100%;
  background: var(--primary-background-color);
  color: var(--primary-text-color);
  font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
}
header {
  background: var(--app-header-background-color, var(--card-background-color));
  color: var(--app-header-text-color, var(--primary-text-color));
  border-bottom: 1px solid var(--divider-color);
  position: sticky;
  top: 0;
  z-index: 2;
}
.bar { display: flex; align-items: center; gap: 8px; padding: 4px 16px 0 4px; min-height: 56px; flex-wrap: wrap; }
.bar h1 { margin: 0 0 0 12px; font-size: 20px; font-weight: 400; flex: 1; }
.bar select {
  font: inherit; color: var(--primary-text-color); background: var(--card-background-color);
  border: 1px solid var(--divider-color); border-radius: 8px; padding: 6px 8px; min-height: 36px;
}
.sub { padding: 0 16px 4px; font-size: 13px; opacity: 0.8; }
nav { display: flex; flex-wrap: wrap; gap: 2px; padding: 0 8px; }
nav button {
  border: 0; background: transparent; color: inherit; opacity: 0.75; font: 500 14px inherit;
  font-family: inherit; padding: 12px 14px; min-height: 44px; cursor: pointer;
  border-bottom: 2px solid transparent;
}
nav button.sel { opacity: 1; color: var(--primary-color); border-bottom-color: var(--primary-color); }
main { max-width: 1240px; margin: 0 auto; padding: 16px; box-sizing: border-box; display: flex; flex-direction: column; gap: 16px; }
.card {
  background: var(--card-background-color); border: 1px solid var(--divider-color);
  border-radius: var(--ha-card-border-radius, 12px); padding: 16px; box-sizing: border-box;
}
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 16px; align-items: start; }
.grid.devices { grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); }
h2 { margin: 0 0 10px; font-size: 16px; font-weight: 500; }
.kv { display: grid; grid-template-columns: auto 1fr; gap: 6px 16px; font-size: 14px; }
.k, .note { color: var(--secondary-text-color); font-size: 13px; }
.note { margin: 12px 0 0; }
.chip {
  display: inline-block; border: 1px solid var(--divider-color); background: var(--secondary-background-color);
  border-radius: 14px; padding: 2px 10px; font-size: 12px; font-weight: 500; margin: 2px 4px 2px 0;
}
.chip.on { background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.15); border-color: transparent; color: var(--primary-color); }
.chip.warn { background: rgba(var(--rgb-warning-color, 255, 166, 0), 0.18); border-color: transparent; color: var(--warning-color, #a34700); }
.chip.ok { background: rgba(var(--rgb-success-color, 67, 160, 71), 0.18); border-color: transparent; color: var(--success-color, #2e6b33); }
.scroll { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: 14px; }
th { text-align: left; font-size: 12px; font-weight: 500; color: var(--secondary-text-color); padding: 8px; white-space: nowrap; }
td { padding: 9px 8px; border-top: 1px solid var(--divider-color); vertical-align: top; }
td.name { font-weight: 500; }
td.name .k { font-weight: 400; }
td.link { width: 40px; padding: 2px; text-align: right; }
tr.zone { cursor: pointer; }
tr.zone:hover, tr.zone:focus-visible { background: var(--secondary-background-color); outline: none; }
tr.more td { border-top: 0; padding-top: 0; }
.more-box {
  margin: 0 0 8px 40px; padding: 12px; border-radius: 10px; background: var(--secondary-background-color);
  display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px;
}
.filters { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.filters button {
  border: 1px solid var(--divider-color); background: var(--card-background-color); color: inherit;
  border-radius: 16px; padding: 6px 12px; font: inherit; font-size: 13px; min-height: 36px; cursor: pointer;
}
.filters button.sel { border-color: var(--primary-color); color: var(--primary-color); }
.filters .hint { margin-left: auto; }
button[data-entity] {
  border: 0; background: transparent; color: var(--secondary-text-color); cursor: pointer; padding: 0;
  width: 36px; height: 36px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center;
  vertical-align: middle;
}
button[data-entity]:hover, button[data-entity]:focus-visible { color: var(--primary-color); background: var(--secondary-background-color); }
.item { display: flex; justify-content: space-between; gap: 12px; align-items: center; border-top: 1px solid var(--divider-color); padding-top: 8px; margin-top: 8px; font-size: 14px; }
.item .k { text-align: right; }
.message { padding: 32px 16px; text-align: center; color: var(--secondary-text-color); }
.bar button.download, .actions button {
  font: inherit; font-size: 14px; font-weight: 500; color: var(--primary-color); background: transparent;
  border: 1px solid var(--divider-color); border-radius: 18px; padding: 6px 14px; min-height: 36px; cursor: pointer;
}
.actions button.primary { background: var(--primary-color); color: var(--text-primary-color, #fff); border-color: transparent; }
.actions button:disabled { opacity: 0.6; cursor: default; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-top: 12px; }
.intro p { margin: 0; font-size: 14px; }
.intro .note { margin-top: 12px; }
.note.warn { color: var(--warning-color, #a34700); }
.spinner {
  width: 16px; height: 16px; border-radius: 50%; border: 2px solid var(--divider-color);
  border-top-color: var(--primary-color); animation: spin 0.8s linear infinite; display: inline-block;
}
@keyframes spin { to { transform: rotate(360deg); } }
td.secret { font-family: var(--code-font-family, monospace); }
`;

// The element exists only in a browser (the tests import the functions above)
function defineElement() {
  class InimSmartLivingPanel extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._tab = "overview";
      this._area = null;
      this._open = new Set();
      this._entryId = null;
      this._panels = null;
      this._error = null;
      this._requested = false;
      this._private = new PrivateData();
    }

    // Leaving the page drops the private data, from the page's content too:
    // the element may be shown again later
    disconnectedCallback() {
      this._private.clear();
      if (this._tab === PRIVATE_TAB) this._render();
    }

    set hass(hass) {
      const first = !this._hass;
      const language = this._language;
      this._hass = hass;
      if (this._menu) this._menu.hass = hass;
      if (!this._requested) {
        this._requested = true;
        this._load();
      }
      if (first || language !== this._language) this._render();
      else this._updateNow();
    }

    get hass() {
      return this._hass;
    }

    set narrow(narrow) {
      this._narrow = narrow;
      if (this._menu) this._menu.narrow = narrow;
    }

    set panel(panel) {
      this._panelInfo = panel;
    }

    get _language() {
      return this._hass?.locale?.language || this._hass?.language || "en";
    }

    async _load() {
      try {
        const reply = await this._hass.callWS({ type: WS_TYPE });
        this._panels = reply.panels;
        this._error = null;
      } catch (err) {
        this._error = err?.message || String(err);
      }
      this._render();
    }

    get _current() {
      if (!this._panels?.length) return null;
      return this._panels.find((item) => item.entry_id === this._entryId) || this._panels[0];
    }

    _render() {
      if (!this._hass) return;
      const t = texts(this._language);
      const panel = this._current;
      const picker =
        this._panels?.length > 1
          ? `<select aria-label="${esc(t.panelPicker)}">${this._panels
              .map(
                (item) =>
                  `<option value="${esc(item.entry_id)}"${
                    item === panel ? " selected" : ""
                  }>${esc(item.title)}</option>`,
              )
              .join("")}</select>`
          : "";
      const tabs = panel
        ? `<nav aria-label="${esc(t.title)}">${TABS.map(
            (tab) =>
              `<button data-tab="${tab}" class="${tab === this._tab ? "sel" : ""}"${
                tab === this._tab ? ' aria-current="page"' : ""
              }>${esc(t.tabs[tab])}</button>`,
          ).join("")}</nav>`
        : "";
      const title = panel && this._panels.length === 1 ? `${t.title} · ${panel.title}` : t.title;
      this.shadowRoot.innerHTML = `<style>${STYLE}</style>
        <header>
          <div class="bar"><span class="menu"></span><h1>${esc(title)}</h1>${picker}${
            panel
              ? `<button class="download" title="${esc(t.downloadHint)}">${esc(t.download)}</button>`
              : ""
          }</div>
          ${panel ? `<div class="sub">${esc(t.subtitle)}</div>` : ""}
          ${tabs}
        </header>
        <main>${this._body(t, panel)}</main>`;
      this._attachMenu();
      this._bind(t);
      this._updateNow();
    }

    _attachMenu() {
      const holder = this.shadowRoot.querySelector(".menu");
      if (!holder) return;
      if (!this._menu) this._menu = document.createElement("ha-menu-button");
      this._menu.hass = this._hass;
      this._menu.narrow = this._narrow;
      holder.appendChild(this._menu);
    }

    _body(t, panel) {
      if (this._error) return `<div class="message">${esc(fill(t.error, { error: this._error }))}</div>`;
      if (this._panels === null) return `<div class="message">${esc(t.loading)}</div>`;
      if (!panel) return `<div class="message">${esc(t.noPanels)}</div>`;
      switch (this._tab) {
        case "areas":
          return this._areas(t, panel);
        case "zones":
          return this._zones(t, panel);
        case "scenarios":
          return this._scenarios(t, panel);
        case "outputs":
          return this._outputs(t, panel);
        case "devices":
          return this._devices(t, panel);
        case PRIVATE_TAB:
          return this._privateData(t, panel);
        default:
          return this._overview(t, panel);
      }
    }

    _link(entityId, name, t) {
      if (!entityId) return "";
      const label = fill(t.openEntity, { name });
      return `<button data-entity="${esc(entityId)}" aria-label="${esc(label)}" title="${esc(
        label,
      )}"><ha-icon icon="mdi:open-in-new"></ha-icon></button>`;
    }

    _table(headers, rows) {
      if (!rows.length) return "";
      return `<section class="card scroll"><table><thead><tr>${headers
        .map((h) => `<th scope="col">${esc(h)}</th>`)
        .join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></section>`;
    }

    _overview(t, panel) {
      const cards = overviewCards(panel, t, this._language, profileTimeZone(this._hass));
      return `<div class="grid">${cards
        .map(
          (card) => `<section class="card"><h2>${esc(card.title)}</h2>
            ${card.rows.length ? `<div class="kv">${card.rows
              .map(([k, v]) => `<span class="k">${esc(k)}</span><span>${value(v)}</span>`)
              .join("")}</div>` : ""}
            ${card.note ? `<p class="note">${esc(card.note)}</p>` : ""}</section>`,
        )
        .join("")}</div>`;
    }

    _areas(t, panel) {
      const rows = areaRows(panel, t).map(
        (row) => `<tr><td>${row.number}</td>
          <td class="name">${esc(row.name)}<br><span class="k">${esc(row.zones)}</span></td>
          <td>${esc(row.exit)}</td><td>${esc(row.entry)}</td><td>${esc(row.entry2)}</td>
          <td>${esc(row.preArmWarning)}</td><td>${esc(row.patrol)}</td><td>${esc(row.timer)}</td>
          <td>${row.options.map((text) => chip({ text, tone: "on" })).join("")}</td>
          <td class="link">${this._link(row.entity, row.name, t)}</td></tr>`,
      );
      return (
        this._table(
          ["#", t.area, t.exit, t.entry, t.entry2, t.preArmWarning, t.patrol, t.timer, t.options, ""],
          rows,
        ) || `<div class="message">${esc(t.nothing)}</div>`
      );
    }

    _zones(t, panel) {
      const filters = zoneFilters(panel, t);
      if (!filters.some((item) => item.key === this._area)) this._area = null;
      const bar = `<div class="filters"><span class="k">${esc(t.area)}</span>${filters
        .map(
          (item) =>
            `<button data-area="${item.key === null ? "" : item.key}" class="${
              item.key === this._area ? "sel" : ""
            }" aria-pressed="${item.key === this._area}">${esc(item.label)}</button>`,
        )
        .join("")}<span class="k hint">${esc(t.zonesHint)}</span></div>`;
      const rows = zoneRows(panel, t, this._area).map((row) => {
        const open = this._open.has(row.number);
        const main = `<tr class="zone" tabindex="0" data-zone="${row.number}" aria-expanded="${open}">
          <td>${row.number}</td><td class="name">${esc(row.name)}</td><td>${esc(row.area)}</td>
          <td>${esc(row.type)}</td><td>${esc(row.balancing)}</td><td>${esc(row.sensor)}</td>
          <td>${esc(row.where)}</td><td><span class="chip now" data-now="${esc(row.entity || "")}">—</span></td>
          <td class="link">${this._link(row.entity, row.name, t)}</td></tr>`;
        if (!open) return main;
        const half = Math.ceil(row.details.length / 2);
        const kv = (items) =>
          `<div class="kv">${items
            .map(([k, v]) => `<span class="k">${esc(k)}</span><span>${esc(v)}</span>`)
            .join("")}</div>`;
        return `${main}<tr class="more"><td colspan="9"><div class="more-box">
          ${kv(row.details.slice(0, half))}${kv(row.details.slice(half))}
          <div><span class="k">${esc(t.options)}</span><br>${
            row.options.map((text) => chip({ text, tone: "on" })).join("") || esc(t.none)
          }</div></div></td></tr>`;
      });
      return `${bar}${
        this._table(
          ["#", t.zone, t.area, t.type, t.balancing, t.sensor, t.where, t.now, ""],
          rows,
        ) || `<div class="message">${esc(t.nothing)}</div>`
      }`;
    }

    _scenarios(t, panel) {
      const { columns, rows } = scenarioTable(panel, t);
      const body = rows.map(
        (row) => `<tr><td>${row.number}</td><td class="name">${esc(row.name)}</td>
          ${row.cells.map((cell) => `<td>${chip({ text: cell.text, tone: cell.on ? "on" : "" })}</td>`).join("")}
          <td>${esc(row.output)}</td><td>${esc(row.homeAssistant)}</td>
          <td class="link">${this._link(row.entity, row.name, t)}</td></tr>`,
      );
      const table = this._table(
        ["#", t.scenario, ...columns.map((column) => column.label), t.switches, t.inHomeAssistant, ""],
        body,
      );
      if (!table) return `<div class="message">${esc(t.nothing)}</div>`;
      return table.replace(/<\/section>$/, `<p class="note">${esc(t.scenarioNote)}</p></section>`);
    }

    _outputs(t, panel) {
      const rows = outputRows(panel, t).map(
        (row) => `<tr><td>${esc(row.number)}</td><td class="name">${esc(row.name)}</td>
          <td>${esc(row.kind)}</td><td>${esc(row.homeAutomation)}</td>
          <td>${row.options.map((text) => chip({ text })).join("")}</td><td>${esc(row.maySwitch)}</td>
          <td class="link">${this._link(row.entity, row.name, t)}</td></tr>`,
      );
      return (
        this._table(["#", t.output, t.kind, t.homeAutomation, t.options, t.maySwitch, ""], rows) ||
        `<div class="message">${esc(t.nothing)}</div>`
      );
    }

    _devices(t, panel) {
      return `<div class="grid devices">${deviceCards(panel, t)
        .map(
          (card) => `<section class="card"><h2>${esc(card.title)}</h2>${
            card.note
              ? `<p class="note">${esc(card.note)}</p>`
              : card.items.length
                ? card.items
                    .map(
                      (item) =>
                        `<div class="item"><span>${esc(item.name)}</span><span class="k">${esc(
                          item.detail,
                        )}${item.entity ? ` ${this._link(item.entity, item.name, t)}` : ""}</span></div>`,
                    )
                    .join("")
                : `<p class="note">${esc(t.none)}</p>`
          }</section>`,
        )
        .join("")}</div>`;
    }

    _privateData(t, panel) {
      const state = this._private;
      const shown = state.shown(panel.entry_id);
      const loading = state.loading && state.entryId === panel.entry_id;
      const actions = [
        `<button class="primary" data-private="show"${loading ? " disabled" : ""}>${esc(
          shown ? t.privateReadAgain : t.privateShow,
        )}</button>`,
        shown ? `<button data-private="hide">${esc(t.privateHide)}</button>` : "",
        loading ? `<span class="spinner" aria-hidden="true"></span><span class="k">${esc(t.privateReading)}</span>` : "",
      ].join("");
      const error = state.error && state.entryId === panel.entry_id ? state.error : null;
      let body = "";
      if (shown) {
        const { fallback, cards } = privateCards(shown, panel, t);
        body = `${fallback ? `<p class="note warn">${esc(t.privateFallback)}</p>` : ""}
          <div class="grid">${cards.map((card) => this._privateCard(card)).join("")}</div>`;
      }
      return `<section class="card intro"><p>${esc(t.privateIntro)}</p>
          <div class="actions">${actions}</div>
          ${error ? `<p class="note warn" role="alert">${esc(error)}</p>` : ""}
          ${shown ? `<p class="note">${esc(t.privateKeepSafe)}</p>` : ""}</section>${body}`;
    }

    _privateCard(card) {
      let content = "";
      if (card.columns) {
        content = card.rows.length
          ? `<div class="scroll"><table><thead><tr>${card.columns
              .map((h) => `<th scope="col">${esc(h)}</th>`)
              .join("")}</tr></thead><tbody>${card.rows
              .map(
                (row) => `<tr><td>${row.number}</td><td class="name">${esc(row.name)}${row.chips
                  .map((item) => ` ${chip(item)}`)
                  .join("")}</td><td class="secret">${esc(row.value)}</td></tr>`,
              )
              .join("")}</tbody></table></div>`
          : "";
      } else {
        content = `<div class="kv">${card.rows
          .map(([k, v]) => `<span class="k">${esc(k)}</span><span class="secret">${esc(v)}</span>`)
          .join("")}</div>`;
      }
      return `<section class="card"><h2>${esc(card.title)}</h2>${content}${
        card.note ? `<p class="note">${esc(card.note)}</p>` : ""
      }</section>`;
    }

    async _showPrivate() {
      const panel = this._current;
      if (!panel) return;
      const token = this._private.start(panel.entry_id);
      this._render();
      try {
        const data = await this._hass.callWS({ type: PRIVATE_WS_TYPE, entry_id: panel.entry_id });
        this._private.finish(token, data);
      } catch (err) {
        this._private.fail(token, privateErrorText(err, texts(this._language)));
      }
      this._render();
    }

    _download() {
      const panel = this._current;
      if (!panel) return;
      // The private data only while it is on screen
      const shown = this._tab === PRIVATE_TAB ? this._private.shown(panel.entry_id) : null;
      const text = JSON.stringify(downloadContent(panel, shown), null, 2);
      const url = URL.createObjectURL(new Blob([text], { type: "application/json" }));
      const link = document.createElement("a");
      link.href = url;
      link.download = downloadFileName(panel);
      this.shadowRoot.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 0);
    }

    _bind() {
      const root = this.shadowRoot;
      root.querySelector("select")?.addEventListener("change", (ev) => {
        this._entryId = ev.target.value;
        this._area = null;
        this._open.clear();
        this._private.clear();
        this._render();
      });
      for (const button of root.querySelectorAll("nav button")) {
        button.addEventListener("click", () => {
          if (button.dataset.tab !== this._tab) this._private.clear();
          this._tab = button.dataset.tab;
          this._render();
        });
      }
      root.querySelector("button.download")?.addEventListener("click", () => this._download());
      root.querySelector('button[data-private="show"]')?.addEventListener("click", () =>
        this._showPrivate(),
      );
      root.querySelector('button[data-private="hide"]')?.addEventListener("click", () => {
        this._private.clear();
        this._render();
      });
      for (const button of root.querySelectorAll(".filters button")) {
        button.addEventListener("click", () => {
          this._area = button.dataset.area === "" ? null : Number(button.dataset.area);
          this._render();
        });
      }
      for (const button of root.querySelectorAll("button[data-entity]")) {
        button.addEventListener("click", (ev) => {
          ev.stopPropagation();
          this.dispatchEvent(
            new CustomEvent("hass-more-info", {
              detail: { entityId: button.dataset.entity },
              bubbles: true,
              composed: true,
            }),
          );
        });
      }
      for (const row of root.querySelectorAll("tr.zone")) {
        const toggle = () => {
          const number = Number(row.dataset.zone);
          if (this._open.has(number)) this._open.delete(number);
          else this._open.add(number);
          this._render();
          this.shadowRoot.querySelector(`tr.zone[data-zone="${number}"]`)?.focus();
        };
        row.addEventListener("click", toggle);
        row.addEventListener("keydown", (ev) => {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            toggle();
          }
        });
      }
    }

    // Only the "Now" chips follow the states; the rest is the stored programming
    _updateNow() {
      for (const node of this.shadowRoot.querySelectorAll("[data-now]")) {
        const now = nowState(this._hass, node.dataset.now);
        node.textContent = now.text;
        node.classList.toggle("warn", now.active);
      }
    }
  }

  if (!customElements.get(ELEMENT)) {
    customElements.define(ELEMENT, InimSmartLivingPanel);
  }
}

if (typeof window !== "undefined" && typeof customElements !== "undefined") {
  defineElement();
}
