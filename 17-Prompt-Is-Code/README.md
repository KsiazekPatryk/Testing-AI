# 17 — A Prompt Is Code Too

**[English](#english) · [Polski](#polski)**

---

## English

Companion code for the post **A Prompt Is Code Too** (in Polish: „Prompt to też kod”) on [paprico.substack.com](https://paprico.substack.com/).

This post is about changing a running system safely, because many AI regressions do not come from the model. They come from what changed around it. The folder covers:

- why changes to the instructions around a model have to ship like code;
- what EvalOps is;
- how to earn traffic gradually;
- how a canary differs from an experiment;
- what happens when a safety valve fails.

Runs without an API key and without installing any packages (Python 3.9+). Everything here (files, code, output) is in English. All systems, releases and numbers are simulated.

### Run it

```bash
python prompt_is_code.py                # one release = six components; an edit nobody released
python config_is_behaviour.py           # "/" on a blocklist, "*" on a refund tool, threshold 0.0
python evalops_loop.py                  # dataset, task, scorer, experiment, judge calibration, promotion
python progressive_rollout.py           # shadow -> 1% -> 5% -> 25%, with rules written before the start
python canary_is_not_experiment.py      # randomization unit, guardrails, peeking, novelty, biased canary
python safety_valve.py                  # stale paths, a skewed canary, shadow without tool logs, rollback
python exercise/check_last_change.py    # the exercise from the post
python -m unittest -v test_prompt_is_code
```

### A prompt is code too (`prompt_is_code.py`)

A release is a bundle of six components, each with its own fingerprint (`data/bundles.json`): the system prompt, policy documents, the retrieval index, tool schemas, the judge and rubric, and the data and labels.

- **What changed from r41 to r42:** the model stayed the same, and five of the six components changed. `refund_status` fell from 94% to 79%.
- **The cause:** the traces show it was the tool schema. `get_order` renamed `order_id` to `orderId`, so the agent's calls fell back to "the customer's most recent order".
- **A new judge needs a new baseline:** the judge's rubric changed in the same release. Re-scoring r41 with the new rubric shows that part of the drop came from the stricter judge.
- **An edit nobody released:** the system prompt in production matches no release manifest. Someone added "If the customer is upset, always offer a 10% voucher" by hand.
- **The release record:** the script ends with what a release record must hold: version, author, bundle fingerprint, eval run, approver and rollback target.

### The data was the behaviour (`config_is_behaviour.py`)

In 2009 the entry "/" on the malicious-sites list made almost every search result look dangerous. Nothing broke in the code.

- **Syntax and meaning checks:** blocklist update v119 is checked against 2,000 known-good and 40 known-bad URLs. Five of its seven new entries are rejected: `/` (matches 100% of known-good URLs), an empty and a whitespace entry, `%2F` (decodes to `/`), and a domain written with a Cyrillic "а".
- **The same checks for AI rules:** update v32 has four problems:
  - `issue_refund` allowed for every role (`*`);
  - a judge threshold of 0.0 that passes every known-bad example;
  - an empty safety topic;
  - a safety topic silently dropped.
- **Gradual rollout:** with a revert rule written in advance, a bad list reaches 1% of traffic and goes back to the last known good version.

### EvalOps: a loop, not a spreadsheet (`evalops_loop.py`)

The script walks through the eight elements of the loop on 300 eval cases (`data/eval_cases.jsonl`):

- **Experiment record:** it holds the dataset, the task, the scorers and the trace store. A spreadsheet row does not know which code, prompt and scorer produced a result.
- **Prompt v13 against v12:** better overall (91% → 94%) and cheaper ($0.0299 → $0.0243 per case), but privacy falls from 95% to 81% (p = 0.013).
- **The small CI suite:** v13 passes all 25 cases, because the prompt was tuned until the suite was green. It passes 93% of the other 275.
- **Testing the judge:** the LLM judge agrees with human labels in 75% of privacy cases, so it cannot be trusted alone there.
- **Independent signals:** the script shows the agreement between judge, assertions and human labels, with the disagreements counted.
- **Promotion:** 17 surprises and regressions become new regression tests, 11 of them about privacy.

### Earn traffic gradually (`progressive_rollout.py`)

The rollout plan and its rules were written and signed before the start (`data/rollout_plan.json`). The script checks it against 14 days of rollout data (`data/rollout_days.jsonl`):

- **Which traffic:** a 5% canary of easy cases says the candidate is better (−0.15 points). A stratified 5% canary shows it is worse (+0.61 points), because the candidate is twice as bad on refund disputes.
- **Day by day:** the team expanded after good-looking days. The written rules said STAY at the end of the 1% stage (too little traffic) and ROLLBACK on the first 5% day. Leading indicators rose from 1.4× to 2.1× baseline during the 5% stage, and complaints doubled only at 25%.
- **The one good day:** taken alone, one day at 1% looks significantly better. The next day the candidate's failure rate was 4.9%.

### A canary is not an experiment (`canary_is_not_experiment.py`)

The script runs five simulations with a fixed seed:

1. **Randomization unit:** randomizing single messages for an agent with memory erases a true +4% lift (it measures +0.0%). Randomizing users recovers it (+4.2%).
2. **One primary outcome, chosen up front:** cost falls 19%, but the primary outcome chosen beforehand and three guardrails go the wrong way.
3. **Peeking:** in 1,000 A/A tests, stopping at the first p < 0.05 gives 26.3% false positives, against 6.5% with an analysis date fixed up front.
4. **Novelty effect:** the lift is +6.3% in week 1 and +1.1% in week 4.
5. **Biased canary:** a canary of employees and friendly customers shows +1.6%, while the effect on the whole user base is −3.3%.

### A safety valve can fail too (`safety_valve.py`)

The script applies the Knight Capital lesson (2012) to the fleet state after "r42 deployed everywhere" (`data/fleet_state.json`):

- **Consistency:** 3 of 7 serving paths differ from the release (35% of traffic). One replica still has the old tool schema, the e-mail agent runs prompt r40, and an EU index still holds refund policy v6.
- **The canary:** it holds 38% enterprise accounts, against 5% in the population, because migrated accounts have consecutive ids that fall into the same hash buckets.
- **Shadow mode:** answers are 99.1% equivalent, but the candidate attempts 3.1% writes against 0.4% for the baseline. Those writes were suppressed in shadow, so nobody saw them.
- **Rollback:** the target tag was overwritten, all 120 pods would restart at once with headroom for 30, and the rollback has never been practised.
- **Every valve:** for each safety valve, the script asks how fast we would know if it failed. For three of the five, we would not.

### The exercise from the post

> Find the last time someone changed the system prompt or a policy document in your system, and answer: Does the change have a version and an author? Did it go through an evaluation before deployment? Can you go back to the previous version within minutes, and have you ever practised it?

1. Run `python exercise/check_last_change.py`. The example (the voucher line added in production) has gaps on all three questions.
2. Open `exercise/my_last_change.json` and describe your own last change.

### Files

| File | Role |
|---|---|
| `releasekit.py` | Fingerprints, Wilson interval, two-proportion p-value |
| `generate_data.py`, `data/` | Example data used by every script (always the same content) |
| `prompt_is_code.py` | Release bundles, the cause of a regression, re-scoring with a new judge, production vs manifest |
| `config_is_behaviour.py` | Syntax and meaning checks for lists and AI rules, gradual rollout, last known good |
| `evalops_loop.py` | The eight elements of the loop, a small suite that overfits, judge calibration, promotion |
| `progressive_rollout.py` | Stages, rules written in advance, traffic mix, leading indicators, the one good day |
| `canary_is_not_experiment.py` | Randomization unit, primary outcome and guardrails, peeking, novelty, biased canary |
| `safety_valve.py` | Fleet consistency, canary mix, shadow with tool logs, rollback checks, valve detection times |
| `exercise/` | The exercise: check your last prompt or policy change |
| `test_prompt_is_code.py` | Unit tests |

---

## Polski

Przykład do wpisu **„Prompt to też kod”** na [paprico.substack.com](https://paprico.substack.com/).

Ten wpis jest o tym, jak bezpiecznie wprowadzać zmiany do działającego systemu, bo wiele regresji AI nie pochodzi z modelu, tylko z tego, co zmieniło się wokół niego. Folder pokazuje:

- dlaczego zmiany instrukcji wokół modelu trzeba wydawać jak kod;
- czym jest EvalOps;
- jak zdobywać ruch stopniowo;
- czym canary różni się od eksperymentu;
- co się dzieje, gdy zawodzi zawór bezpieczeństwa.

Działa bez klucza API i bez instalowania pakietów (Python 3.9+). Wszystko w tym folderze (pliki, kod, komunikaty) jest po angielsku. Wszystkie systemy, wydania i liczby są symulowane.

### Uruchom

```bash
python prompt_is_code.py                # jedno wydanie = sześć składników; zmiana, której nikt nie wydał
python config_is_behaviour.py           # "/" na liście blokad, "*" na narzędziu zwrotów, próg 0.0
python evalops_loop.py                  # zbiór, zadanie, oceniacz, eksperyment, kalibracja sędziego, promocja
python progressive_rollout.py           # cień -> 1% -> 5% -> 25%, z regułami spisanymi przed startem
python canary_is_not_experiment.py      # jednostka losowania, metryki ochronne, podglądanie, nowość, stronniczy canary
python safety_valve.py                  # nieaktualne ścieżki, przekrzywiony canary, cień bez logów narzędzi, rollback
python exercise/check_last_change.py    # ćwiczenie z artykułu
python -m unittest -v test_prompt_is_code
```

### Prompt to też kod (`prompt_is_code.py`)

Wydanie to pakiet sześciu składników, każdy z własnym odciskiem (`data/bundles.json`): prompt systemowy, dokumenty polityk, indeks wyszukiwania, schematy narzędzi, sędzia z rubryką oraz dane z etykietami.

- **Co się zmieniło między r41 a r42:** model został ten sam, a pięć z sześciu składników się zmieniło. `refund_status` spadł z 94% do 79%.
- **Przyczyna:** ślady pokazują, że winny jest schemat narzędzia. `get_order` zmienił nazwę parametru z `order_id` na `orderId`, więc wywołania agenta wpadały w wartość domyślną „ostatnie zamówienie klienta”.
- **Nowy sędzia wymaga nowej linii bazowej:** w tym samym wydaniu zmieniła się rubryka sędziego. Ponowna ocena r41 nową rubryką pokazuje, że część spadku wynikała z surowszego sędziego.
- **Zmiana, której nikt nie wydał:** prompt systemowy na produkcji nie pasuje do żadnego manifestu wydania. Ktoś ręcznie dopisał „If the customer is upset, always offer a 10% voucher”.
- **Zapis wydania:** na koniec skrypt pokazuje, co musi zawierać zapis wydania: wersję, autora, odcisk pakietu, przebieg ewaluacji, osobę zatwierdzającą i cel rollbacku.

### Dane były zachowaniem (`config_is_behaviour.py`)

W 2009 roku wpis „/” na liście złośliwych stron sprawił, że prawie każdy wynik wyszukiwania wyglądał na niebezpieczny. W kodzie nic się nie zepsuło.

- **Sprawdzenie składni i znaczenia:** aktualizacja listy v119 jest sprawdzana na 2000 znanych dobrych i 40 znanych złych adresach. Pięć z siedmiu nowych wpisów zostaje odrzuconych: `/` (pasuje do 100% dobrych adresów), wpis pusty i wpis z samych spacji, `%2F` (po zdekodowaniu daje `/`) oraz domena z cyrylicznym „а”.
- **Te same sprawdzenia dla reguł AI:** aktualizacja v32 ma cztery problemy:
  - `issue_refund` dozwolone dla każdej roli (`*`);
  - próg sędziego 0,0, który przepuszcza wszystkie znane złe przykłady;
  - pusty temat bezpieczeństwa;
  - temat bezpieczeństwa po cichu usunięty.
- **Wdrażanie stopniowe:** dzięki regule wycofania spisanej z góry zła lista trafia do 1% ruchu i wraca do ostatniej dobrej wersji.

### EvalOps: cykl, nie arkusz (`evalops_loop.py`)

Skrypt przechodzi przez osiem elementów pętli na 300 przypadkach ewaluacyjnych (`data/eval_cases.jsonl`):

- **Zapis eksperymentu:** zawiera zbiór, zadanie, oceniaczy i miejsce przechowywania śladów. Wiersz arkusza nie wie, jaki kod, prompt i oceniacz wytworzyły wynik.
- **Prompt v13 kontra v12:** lepiej ogółem (91% → 94%) i taniej (0,0299 $ → 0,0243 $ na przypadek), ale prywatność spada z 95% do 81% (p = 0,013).
- **Mały zestaw w CI:** v13 przechodzi wszystkie 25 przypadków, bo prompt stroiono, aż zestaw zrobił się zielony. Pozostałych 275 przechodzi w 93%.
- **Testowanie sędziego:** sędzia LLM zgadza się z etykietami ludzi w 75% przypadków prywatności, więc tam nie można mu ufać samemu.
- **Niezależne sygnały:** skrypt pokazuje zgodność sędziego, asercji i etykiet ludzi, z policzonymi rozbieżnościami.
- **Promocja:** 17 niespodzianek i regresji staje się nowymi testami regresji, z czego 11 dotyczy prywatności.

### Zdobywaj ruch stopniowo (`progressive_rollout.py`)

Plan wdrożenia i jego reguły zostały spisane i podpisane przed startem (`data/rollout_plan.json`). Skrypt sprawdza go na 14 dniach danych z wdrożenia (`data/rollout_days.jsonl`):

- **Dobór ruchu:** 5% canary z samych łatwych przypadków mówi, że kandydat jest lepszy (−0,15 pkt). Warstwowy 5% canary pokazuje, że jest gorszy (+0,61 pkt), bo kandydat jest dwa razy gorszy przy sporach o zwrot.
- **Dzień po dniu:** zespół rozszerzał ruch po dobrze wyglądających dniach. Spisane reguły mówiły STAY na koniec etapu 1% (za mało ruchu) i ROLLBACK pierwszego dnia etapu 5%. Wskaźniki wyprzedzające wzrosły w etapie 5% z 1,4× do 2,1× poziomu bazowego, a skargi podwoiły się dopiero przy 25%.
- **Jeden dobry dzień:** jeden dzień przy 1% ruchu, wzięty osobno, wygląda na istotnie lepszy. Następnego dnia odsetek błędów kandydata wyniósł 4,9%.

### Canary to nie eksperyment (`canary_is_not_experiment.py`)

Skrypt przeprowadza pięć symulacji ze stałym ziarnem:

1. **Jednostka losowania:** losowanie pojedynczych wiadomości dla agenta z pamięcią kasuje prawdziwy wzrost o 4% (mierzy +0,0%). Losowanie użytkowników go odzyskuje (+4,2%).
2. **Jeden główny wynik, wybrany z góry:** koszt spada o 19%, ale wybrany wcześniej główny wynik i trzy metryki ochronne idą w złą stronę.
3. **Podglądanie wyników:** w 1000 testów A/A zatrzymanie przy pierwszym p < 0,05 daje 26,3% fałszywych alarmów, wobec 6,5% przy dacie analizy ustalonej z góry.
4. **Efekt nowości:** wzrost wynosi +6,3% w pierwszym tygodniu i +1,1% w czwartym.
5. **Stronniczy canary:** canary złożony z pracowników i życzliwych klientów pokazuje +1,6%, a efekt na całej bazie użytkowników to −3,3%.

### Zawór bezpieczeństwa też może zawieść (`safety_valve.py`)

Skrypt przenosi lekcję z Knight Capital (2012) na stan floty po „r42 wdrożone wszędzie” (`data/fleet_state.json`):

- **Spójność:** 3 z 7 ścieżek obsługi różnią się od wydania (35% ruchu). Jedna replika ma stary schemat narzędzia, agent mailowy działa na prompcie r40, a indeks EU wciąż ma politykę zwrotów v6.
- **Canary:** ma 38% kont enterprise, wobec 5% w populacji, bo zmigrowane konta mają kolejne identyfikatory, które trafiają do tych samych kubełków hasha.
- **Tryb cienia:** odpowiedzi są w 99,1% równoważne, ale kandydat próbuje zapisów w 3,1% rozmów, wobec 0,4% w wersji bazowej. W trybie cienia te zapisy były wstrzymywane, więc nikt ich nie widział.
- **Rollback:** docelowy tag został nadpisany, wszystkie 120 podów zrestartowałoby się naraz przy zapasie na 30, a rollback nigdy nie był przećwiczony.
- **Każdy zawór:** dla każdego zaworu bezpieczeństwa skrypt pyta, jak szybko dowiemy się o jego awarii. Przy trzech z pięciu: wcale.

### Ćwiczenie z artykułu

> Sprawdź, kiedy ostatnio ktoś zmienił prompt systemowy albo dokument polityki w waszym systemie, i odpowiedz: Czy ta zmiana ma wersję i autora? Czy przeszła przez ewaluację przed wdrożeniem? Czy umiecie wrócić do poprzedniej wersji w ciągu kilku minut i czy kiedykolwiek to przećwiczyliście?

1. Uruchom `python exercise/check_last_change.py`. Przykład (linijka o kuponie dopisana na produkcji) ma luki we wszystkich trzech pytaniach.
2. Otwórz `exercise/my_last_change.json` i opisz swoją ostatnią zmianę.

### Pliki

| Plik | Rola |
|---|---|
| `releasekit.py` | Odciski, przedział Wilsona, p-wartość dla dwóch proporcji |
| `generate_data.py`, `data/` | Przykładowe dane używane przez wszystkie skrypty (zawsze ta sama treść) |
| `prompt_is_code.py` | Pakiety wydań, przyczyna regresji, ponowna ocena nowym sędzią, produkcja a manifest |
| `config_is_behaviour.py` | Sprawdzanie składni i znaczenia list i reguł AI, wdrażanie stopniowe, ostatni dobry stan |
| `evalops_loop.py` | Osiem elementów pętli, mały zestaw, który się przeucza, kalibracja sędziego, promocja |
| `progressive_rollout.py` | Etapy, reguły spisane z góry, dobór ruchu, wskaźniki wyprzedzające, jeden dobry dzień |
| `canary_is_not_experiment.py` | Jednostka losowania, główny wynik i metryki ochronne, podglądanie, nowość, stronniczy canary |
| `safety_valve.py` | Spójność floty, skład canary, cień z logami narzędzi, sprawdzenie rollbacku, czas wykrycia awarii zaworów |
| `exercise/` | Ćwiczenie: sprawdź swoją ostatnią zmianę promptu albo polityki |
| `test_prompt_is_code.py` | Testy jednostkowe |
