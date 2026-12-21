[English](README.md) · **Deutsch** · [Italiano](README.it.md)

# ReefVista für Home Assistant

Zeigt die letzten Wasserwerte deines Riffaquariums aus [ReefVista](https://github.com/reefvista/reefvista) in Home Assistant:
Calcium, Magnesium, KH, Nitrat, Phosphat, Kalium, Temperatur, Salinität und alle weiteren Testparameter, die du in ReefVista
eingeschaltet hast – ein Gerät je Becken.

Jeder Sensor hat als Attribute:

- `measured_at` – wann der Wert gemessen wurde (nicht, wann Home Assistant gefragt hat)
- `target_min`, `target_max` – dein Zielbereich aus ReefVista
- `source` – `test` (Heimtest) oder `icp`: Ein Wert, den du nie zu Hause getestet hast, kommt aus der neuesten ICP-Analyse, die ihn gemessen hat (nicht „nicht nachweisbar“), mit dem Datum der Probe; dann auch `lab` und `analysis_number`. Sobald es einen Heimtest-Wert gibt, gilt dieser.
- `rating` – `in_range`, `near_low` / `near_high` (knapp daneben, in ReefVista gold), `low` / `high` (außerhalb), `no_range`

Ein Sensor **Letzte Messung** zeigt die Zeit der letzten Messung je Becken. Je Becken gibt es außerdem:

- **Werte außerhalb des Zielbereichs** – wie viele eingeschaltete Werte außerhalb ihres Zielbereichs liegen (knapp oder deutlich);
  ihre Namen und Bewertungen in den Attributen `parameters` und `ratings`. Praktisch für eine Benachrichtigung.
- **Letzter Wasserwechsel**, **Nächster Wasserwechsel** und **Wasserwechsel fällig** (an/aus) – aus dem letzten Wasserwechsel, den
  du mit dem Salzrechner protokolliert hast (**Wasserwechsel protokollieren**), und dem Intervall des Beckens in ReefVista. Ohne
  protokollierten Wasserwechsel bleiben sie unbekannt.
- **Dosierung …** – ein Sensor je Produkt (und Komponente) der laufenden Dosierung in ReefVista mit der Menge pro Tag (eine
  Wochenmenge geteilt durch 7, unbekannt bei „bei Bedarf“), mit `amount`, `rhythm` und `remark` als Attributen.

Die Integration liest nur. Sie nutzt den Lese-Schlüssel des MCP-Zugangs von ReefVista, der sonst nichts auf dem Server öffnet.

## Warum keine Grafiken

Ab Werk haben die Sensoren keine Langzeitstatistik. Home Assistant speichert die Zeit, zu der es nach einem Wert gefragt hat, nicht die
Zeit der Messung; ein Test vom Morgen erschiene in Grafiken erst bei der nächsten Abfrage. Der Verlauf mit den echten Zeiten bleibt in
ReefVista. Wer die Statistik trotzdem will, schaltet sie in den Optionen der Integration ein. Die Option betrifft nur die Langzeitstatistik,
nicht den Verlauf der letzten Tage (den regelt der Recorder von Home Assistant). Schaltest du sie wieder aus, bietet Home Assistant
unter **Entwicklerwerkzeuge → Statistiken** an, die gespeicherten Statistiken zu löschen.

## Installieren

Du brauchst einen ReefVista-Server (Version 2026.12.0 oder neuer), den Home Assistant erreicht – z. B. das
[ReefVista-Add-on](https://github.com/reefvista/home-assistant-addon).

1. In HACS dieses Repository als benutzerdefiniertes Repository hinzufügen (Typ *Integration*):
   `https://github.com/reefvista/home-assistant-integration`
2. **ReefVista** installieren und Home Assistant neu starten.
3. In ReefVista unter **Einstellungen → KI-Agenten (MCP)** einen Lese-Schlüssel anlegen.
4. In Home Assistant unter **Einstellungen → Geräte & Dienste → Integration hinzufügen → ReefVista** die Server-Adresse
   (z. B. `http://192.168.1.10:8585`) und den Lese-Schlüssel eintragen.

Läuft ReefVista als [Add-on](https://github.com/reefvista/home-assistant-addon) im selben Home Assistant, erscheint es unter
**Einstellungen → Geräte & Dienste** als **Gefunden** mit eingetragener Adresse (Add-on ab Version 2026.12.0); du trägst nur noch den
Lese-Schlüssel ein. Der Port des Add-ons muss dafür nicht offen sein.

In den Optionen stellst du ein, wie oft Home Assistant den Server fragt (Vorgabe alle 30 Minuten), schaltest die Statistik ein und
wählst die Becken, die in Home Assistant erscheinen. Ein abgewähltes Becken wird samt Gerät und Sensoren entfernt; Becken, die du
später in ReefVista anlegst, sind eingeschaltet.

Lehnt der Server die Adresse ab („Der Server lehnt diese Adresse ab“), nimm seine IP-Adresse oder trag den Namen, den du benutzt, in
ReefVista unter den Server-Adressen ein.

## Fragen und Probleme

Probleme mit der Integration bitte als Issue in diesem Repository: https://github.com/reefvista/home-assistant-integration/issues
Fragen und Ideen zu ReefVista selbst ins Haupt-Repository: https://github.com/reefvista/reefvista

## Lizenz

GPL-3.0-or-later, wie ReefVista. Siehe [LICENSE](LICENSE). Beiträge stehen unter derselben Lizenz; für dieses Repository ist
keine Beitragsvereinbarung nötig. Der Name „ReefVista“ und das App-Symbol fallen nicht unter die Lizenz.
