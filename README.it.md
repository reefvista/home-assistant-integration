[English](README.md) · [Deutsch](README.de.md) · **Italiano**

# ReefVista per Home Assistant

Mostra in Home Assistant gli ultimi valori dell'acqua del tuo acquario marino da [ReefVista](https://github.com/reefvista/reefvista):
calcio, magnesio, KH, nitrati, fosfati, potassio, temperatura, salinità e tutti gli altri parametri che hai attivato in ReefVista –
un dispositivo per vasca.

Ogni sensore ha come attributi:

- `measured_at` – quando il valore è stato misurato (non quando Home Assistant l'ha chiesto)
- `target_min`, `target_max` – il tuo intervallo obiettivo in ReefVista
- `source` – `test` (test casalingo) o `icp`: un valore che non hai mai testato a casa viene dall'analisi ICP più recente che l'ha misurato (non “non rilevabile”), con la data del campione; allora anche `lab` e `analysis_number`. Appena c'è un valore da test casalingo, vale quello.
- `rating` – `in_range`, `near_low` / `near_high` (appena fuori, dorato in ReefVista), `low` / `high` (fuori), `no_range`

Un sensore **Ultima misurazione** mostra l'ora dell'ultima misurazione di ogni vasca. Per ogni vasca ci sono inoltre:

- **Valori fuori intervallo** – quanti valori attivi sono fuori dal loro intervallo obiettivo (di poco o di molto); i loro nomi e
  le valutazioni negli attributi `parameters` e `ratings`. Comodo per una notifica.
- **Ultimo cambio d'acqua**, **Prossimo cambio d'acqua** e **Cambio d'acqua da fare** (acceso/spento) – dall'ultimo cambio d'acqua
  che hai registrato con il calcolatore del sale (**Registra il cambio d'acqua**) e dall'intervallo della vasca in ReefVista. Senza un
  cambio d'acqua registrato restano sconosciuti.
- **Dosaggio …** – un sensore per prodotto (e componente) del dosaggio in corso in ReefVista con la quantità al giorno (una quantità
  settimanale divisa per 7, sconosciuta per “al bisogno”), con `amount`, `rhythm` e `remark` come attributi.

L'integrazione legge soltanto. Usa la chiave di lettura dell'accesso MCP di ReefVista, che non apre nient'altro sul server.

## Perché niente grafici

Di serie i sensori non hanno statistiche a lungo termine. Home Assistant salva l'ora in cui ha chiesto un valore, non quella della
misurazione: un test fatto al mattino comparirebbe nei grafici solo alla richiesta successiva. Lo storico con gli orari veri resta in
ReefVista. Se vuoi comunque le statistiche, attivale nelle opzioni dell'integrazione. L'opzione riguarda solo le statistiche a lungo termine,
non lo storico degli ultimi giorni (quello lo regola il recorder di Home Assistant). Se le disattivi di nuovo, Home Assistant offre in
**Strumenti per sviluppatori → Statistiche** di eliminare le statistiche salvate.

## Installazione

Ti serve un server ReefVista (versione 2026.12.0 o successiva) raggiungibile da Home Assistant – ad esempio
l'[add-on ReefVista](https://github.com/reefvista/home-assistant-addon).

1. In HACS aggiungi questo repository come repository personalizzato (tipo *Integrazione*):
   `https://github.com/reefvista/home-assistant-integration`
2. Installa **ReefVista** e riavvia Home Assistant.
3. In ReefVista crea una chiave di lettura in **Impostazioni → Agenti IA (MCP)**.
4. In Home Assistant vai su **Impostazioni → Dispositivi e servizi → Aggiungi integrazione → ReefVista** e inserisci l'indirizzo del
   server (ad es. `http://192.168.1.10:8585`) e la chiave di lettura.

Se ReefVista gira come [add-on](https://github.com/reefvista/home-assistant-addon) nello stesso Home Assistant, compare in
**Impostazioni → Dispositivi e servizi** come **Rilevato** con l'indirizzo già inserito (add-on dalla versione 2026.12.0); inserisci solo
la chiave di lettura. Per questo la porta dell'add-on non deve essere aperta.

Nelle opzioni imposti ogni quanto Home Assistant interroga il server (di serie ogni 30 minuti), attivi le statistiche e scegli
le vasche che compaiono in Home Assistant. Una vasca deselezionata viene rimossa insieme al dispositivo e ai sensori; le vasche che
aggiungi più tardi in ReefVista sono attive.

Se il server rifiuta l'indirizzo („Il server rifiuta questo indirizzo“), usa il suo indirizzo IP oppure aggiungi il nome che usi agli
indirizzi del server in ReefVista.

## Domande e problemi

Per problemi con l'integrazione apri una issue in questo repository: https://github.com/reefvista/home-assistant-integration/issues
Domande e idee su ReefVista stesso vanno nel repository principale: https://github.com/reefvista/reefvista

## Licenza

GPL-3.0-or-later, come ReefVista. Vedi [LICENSE](LICENSE). I contributi sono rilasciati con la stessa licenza; per questo
repository non serve un accordo per i contributori. Il nome „ReefVista“ e l'icona dell'app non rientrano nella licenza.
