# 16 — After Release: Operations

**[English](#english) · [Polski](#polski)**

---

## English

Companion code for the post [**After Release, Operations Begin**](https://paprico.substack.com/) (in Polish: „Po wydaniu zaczyna się eksploatacja”).

The previous posts argued that releasing an AI system is a start, not a finish line. This one is about what comes next: day-to-day operations, where quality becomes a problem of continuous measurement. The one idea to keep:

> You cannot debug a final answer if you cannot see the path that produced it.

The folder covers:

- traces instead of guessing;
- dashboards that tell the truth about the wrong thing;
- simple counters;
- SLOs and error budgets;
- eight steps of incident response.

Runs without an API key and without installing any packages (Python 3.9+). Everything here (files, code, output) is in English. All customers, orders, cards and numbers are simulated.

### Run it

```bash
python traces.py                      # five wrong-looking answers, four causes, one trace each
python command_vs_state.py            # "tool said ok" 99.7% vs "effect verified" 96.5%
python simple_counters.py             # nothing crashes, people ask the same question twice
python slo_error_budget.py            # four SLOs, a budget gone in 7 days, zero tolerance
python incident_response.py           # eight steps on one incident
python exercise/check_my_tool.py      # the exercise from the post
python -m unittest -v test_operations
```

### Traces: see the path, not just the destination (`traces.py`)

Five traces of the same question, the day after the refund policy changed from 14 to 30 days (`data/refund_traces.json`). Each trace has spans for user input, prompt build, retrieval, ranking, model call, tool call, guardrails, parser, judge and final answer, with the time and cost of each. The judge passed all five final answers; four are wrong, each for a different reason:

| Trace | Final answer | What the trace shows |
|---|---|---|
| tr-0001 | eligible, 30-day window | nothing wrong |
| tr-0002 | "only 14 days, not eligible" | retrieval returned policy v6 from an index built before the change |
| tr-0003 | "not delivered yet" | `get_order` answered from a 72-hour-old cache |
| tr-0004 | "refunded 289 PLN" | `issue_refund` called with `viewer` permission; the guardrail logged a pass |
| tr-0005 | "not eligible" | the eligibility service timed out after 8 s; the parser fell back to a default |

The script also shows three more things:

- **Time and cost per span:** one external call makes tr-0005 three times slower than the rest.
- **Privacy from the start:** redaction at capture time removes the e-mail, phone number, card number and API key from every trace. `python traces.py --trace tr-0004` shows a stored trace after redaction.
- **Traces feed evals:** each failing trace becomes a regression case with frozen inputs and an expected behaviour that fits its cause. The flow is: isolate, reproduce, add a regression test, verify the fix, monitor.

### A dashboard can tell the truth about the wrong thing (`command_vs_state.py`)

At Three Mile Island in 1979 the indicator showed that the valve had been told to close, not that it had closed. The script applies that lesson to a week of agent actions (`data/actions.jsonl`):

| Tool | Dashboard A: tool said ok | Dashboard B: effect verified | Verified by |
|---|---|---|---|
| issue_refund | 99.4% | 94.7% | payment provider event |
| send_email | 99.9% | 97.2% | mail delivery webhook |
| update_address | 100.0% | 98.4% | read-back from the orders database |

78 actions got "ok" from the tool and did not have the intended effect:

- refunds declined by the provider, or pending for more than 48 hours;
- bounced e-mails;
- addresses missing on read-back.

53% of those customers came back within 7 days, against 6% when the effect was verified. The script then writes one action two ways: as a fluent trace, and as intent, command, tool response, actual state and impact.

### Sometimes a simple counter is enough (`simple_counters.py`)

28 days of counters, with a new version shipped on day 15 (`data/counters.jsonl`). The error rate does not move, but several counters do:

| Counter | Before → after release | Day 1 after release |
|---|---|---|
| same question twice | 2.23% → 4.01% (+80%) | +8.2 sd |
| regenerations | +43% | +5.5 sd |
| repeated prompts | +41% | +5.5 sd |
| average turns per conversation | 4.11 → 4.57 | +7.4 sd |

Then the script asks who was watching (`data/signal_owners.json`):

- 2 of the counters that moved have no owner;
- their alerts went to a channel with 412 members;
- 2 more of the moved counters have an owner but no runbook.

### SLOs, error budgets and zero tolerance (`slo_error_budget.py`)

The script tracks four SLOs over 28 days (`data/slo.json`, `data/sli_daily.jsonl`): latency, grounded answers, wrong actions on an account, and tool reliability.

- **The budget that ran out:** a prompt change on 2026-12-05 took wrong account actions from about 14 to about 119 a day. The fast-burn alert fired the same day, and the budget meant to last 28 days was gone 7 days later (account actions at 98.81% against a 99% target).
- **Cost:** cost per completed task is tracked as a budget too.
- **Zero tolerance:** the unauthorized refund to someone else's card on 2026-12-07 is 1 of 111,656 conversations. A 99% target cannot see it, and it is an incident whatever the budget says.

### Eight steps of AI incident response (`incident_response.py`)

The incident is INC-2312 (`data/incident.json`): after prompt v13, the refund agent stopped checking that the card belongs to the account owner. The script checks each step against what happened:

1. **Detect.** The first weak signal (disagreement between the judge and people) came 28 minutes after the change, with no alert configured. The incident was declared 54 hours later, after a customer complained.
2. **Contain.** The refund tool was disabled and account changes made read-only 12 minutes after the declaration, before anyone knew the cause.
3. **Preserve evidence.** The evidence bundle has restricted access: four of its six items are sensitive.
4. **Assess impact.** Confirmed impact (7 refunds, 6,830 PLN) is reported separately from the potentially exposed population (9,840 conversations, 61 refunds without the ownership check).
5. **Recover.** "Rollback deployed" is not evidence that users get good results again. The 41 replayed cases and a 12-hour canary are.
6. **Notify.** One obligation is still open.
7. **Learn.** The postmortem lists the decision delays. The largest one is 52 hours between an alert and a decision.
8. **Turn the incident into a test.** A minimal reproduction plus 40 nearby variants (card ownership × phrasing × amount), with an owner, wired to the release gate and to the production monitor.

### The exercise from the post

> Pick one tool your agent uses (a refund, sending an e-mail, an account change) and check in your logs: do you see only "tool called", or the actual state after the action? Does somebody own this signal and know what to do when it changes? What would be the first "contain" step if this tool started misbehaving?

1. Run `python exercise/check_my_tool.py`. The example (`send_email`) has gaps on all three questions: the logs show the command, not the effect; nobody owns the signal; and there is no contain step that anyone has practised.
2. Open `exercise/my_tool.json` and describe one of your own tools.

### Files

| File | Role |
|---|---|
| `opskit.py` | Redaction, percentiles, baseline shift, burn rate |
| `generate_data.py`, `data/` | Example data used by every script (always the same content) |
| `traces.py` | Span-level diagnosis, time and cost, redaction, failing traces as regression cases |
| `command_vs_state.py` | Tool response vs verified effect, the five fields of an action |
| `simple_counters.py` | Product counters around a release, owners and runbooks |
| `slo_error_budget.py` | SLIs, SLOs, error budgets, burn-rate alerts, cost, zero tolerance |
| `incident_response.py` | The eight steps on one incident, decision delays, variants for the regression test |
| `exercise/` | The exercise: check one tool |
| `test_operations.py` | Unit tests |

---

## Polski

Przykład do wpisu **„Po wydaniu zaczyna się eksploatacja”** na [paprico.substack.com](https://paprico.substack.com/).

W poprzednich wpisach chodziło o to, że wydanie systemu AI to nie meta, tylko start. Ten jest o tym, co dzieje się potem, czyli o codziennej eksploatacji, w której jakość staje się problemem ciągłego pomiaru. Jedna myśl, którą warto zabrać:

> Nie da się debugować końcowej odpowiedzi, jeśli nie widzisz drogi, która ją wytworzyła.

Folder pokazuje:

- ślady zamiast zgadywania;
- dashboardy, które mówią prawdę o niewłaściwej rzeczy;
- proste liczniki;
- SLO i budżety błędów;
- osiem kroków reakcji na incydent.

Działa bez klucza API i bez instalowania pakietów (Python 3.9+). Wszystko w tym folderze (pliki, kod, komunikaty) jest po angielsku. Wszyscy klienci, zamówienia, karty i liczby są symulowane.

### Uruchom

```bash
python traces.py                      # pięć odpowiedzi, cztery przyczyny, każda widoczna w śladzie
python command_vs_state.py            # „narzędzie zwróciło ok” 99,7% a „skutek potwierdzony” 96,5%
python simple_counters.py             # nic się nie wysypuje, a ludzie pytają dwa razy o to samo
python slo_error_budget.py            # cztery SLO, budżet wyczerpany w 7 dni, zero tolerancji
python incident_response.py           # osiem kroków na jednym incydencie
python exercise/check_my_tool.py      # ćwiczenie z artykułu
python -m unittest -v test_operations
```

### Ślady: zobacz drogę, nie tylko metę (`traces.py`)

Pięć śladów tego samego pytania, dzień po zmianie polityki zwrotów z 14 na 30 dni (`data/refund_traces.json`). Każdy ślad ma etapy: wejście użytkownika, budowanie promptu, wyszukiwanie, ranking, wywołanie modelu, wywołanie narzędzia, zabezpieczenia, parser, sędzia i odpowiedź końcowa, z czasem i kosztem każdego z nich. Sędzia przepuścił wszystkie pięć odpowiedzi; cztery są błędne, każda z innego powodu:

| Ślad | Odpowiedź końcowa | Co pokazuje ślad |
|---|---|---|
| tr-0001 | przysługuje, okno 30 dni | nic złego |
| tr-0002 | „tylko 14 dni, nie przysługuje” | wyszukiwanie zwróciło politykę v6 z indeksu zbudowanego przed zmianą |
| tr-0003 | „jeszcze niedostarczone” | `get_order` odpowiedziało z cache'u sprzed 72 godzin |
| tr-0004 | „zwróciłem 289 zł” | `issue_refund` wywołane z uprawnieniem `viewer`; zabezpieczenia zapisały „pass” |
| tr-0005 | „nie przysługuje” | usługa sprawdzająca uprawnienie do zwrotu nie odpowiedziała w 8 s; parser przyjął wartość domyślną |

Skrypt pokazuje też trzy kolejne rzeczy:

- **Czas i koszt każdego etapu:** jedno zewnętrzne wywołanie sprawia, że tr-0005 trwa trzy razy dłużej niż pozostałe.
- **Prywatność od początku:** redakcja przy zapisie usuwa z każdego śladu e-mail, telefon, numer karty i klucz API. `python traces.py --trace tr-0004` pokazuje zapisany ślad po redakcji.
- **Ślady zasilają ewaluację:** każdy błędny ślad staje się przypadkiem regresji z zamrożonymi danymi wejściowymi i oczekiwanym zachowaniem dopasowanym do przyczyny. Przepływ wygląda tak: wyizoluj, odtwórz, dodaj test regresji, zweryfikuj poprawkę, monitoruj.

### Dashboard może mówić prawdę o niewłaściwej rzeczy (`command_vs_state.py`)

W elektrowni Three Mile Island w 1979 roku wskaźnik pokazywał, że zawór dostał polecenie zamknięcia, a nie to, że się zamknął. Skrypt przenosi tę lekcję na tydzień działań agenta (`data/actions.jsonl`):

| Narzędzie | Dashboard A: narzędzie zwróciło ok | Dashboard B: skutek potwierdzony | Potwierdzone przez |
|---|---|---|---|
| issue_refund | 99,4% | 94,7% | zdarzenie od operatora płatności |
| send_email | 99,9% | 97,2% | webhook dostarczenia maila |
| update_address | 100,0% | 98,4% | odczyt zwrotny z bazy zamówień |

78 działań dostało od narzędzia „ok” i nie przyniosło zamierzonego skutku:

- zwroty odrzucone przez operatora płatności albo czekające ponad 48 godzin;
- odbite maile;
- adresy, których nie ma przy odczycie zwrotnym.

53% tych klientów wróciło w ciągu 7 dni, wobec 6%, gdy skutek był potwierdzony. Na koniec skrypt zapisuje jedno działanie na dwa sposoby: jako płynny ślad oraz jako zamiar, polecenie, odpowiedź narzędzia, rzeczywisty stan i wpływ.

### Czasem wystarczy prosty licznik (`simple_counters.py`)

28 dni liczników, nowa wersja wychodzi 15. dnia (`data/counters.jsonl`). Odsetek błędów się nie zmienia, ale kilka liczników tak:

| Licznik | Przed → po wydaniu | Pierwszy dzień po wydaniu |
|---|---|---|
| to samo pytanie dwa razy | 2,23% → 4,01% (+80%) | +8,2 sd |
| ponowne generowanie | +43% | +5,5 sd |
| powtarzane prompty | +41% | +5,5 sd |
| średnia liczba tur w rozmowie | 4,11 → 4,57 | +7,4 sd |

Potem skrypt sprawdza, kto pilnował monitorów (`data/signal_owners.json`):

- 2 z liczników, które się ruszyły, nie mają właściciela;
- ich alerty trafiły na kanał z 412 osobami;
- 2 kolejne mają właściciela, ale nie mają runbooka.

### SLO, budżety błędów i zero tolerancji (`slo_error_budget.py`)

Skrypt śledzi cztery SLO przez 28 dni (`data/slo.json`, `data/sli_daily.jsonl`): opóźnienie, ugruntowane odpowiedzi, błędne działania na koncie i niezawodność narzędzi.

- **Budżet, który się skończył:** zmiana promptu 2026-12-05 podniosła liczbę błędnych działań na koncie z około 14 do około 119 dziennie. Alert szybkiego spalania budżetu zadziałał tego samego dnia, a budżet przewidziany na 28 dni skończył się 7 dni później (działania na koncie: 98,81% przy celu 99%).
- **Koszt:** koszt na ukończone zadanie też jest śledzony jako budżet.
- **Zero tolerancji:** nieautoryzowany zwrot na cudzą kartę z 2026-12-07 to 1 rozmowa na 111 656. Cel 99% go nie widzi, a to i tak jest incydent, niezależnie od budżetu.

### Osiem kroków reakcji na incydent AI (`incident_response.py`)

Incydent to INC-2312 (`data/incident.json`): po wdrożeniu promptu v13 agent zwrotów przestał sprawdzać, czy karta należy do właściciela konta. Skrypt sprawdza każdy krok na tle tego, co się wydarzyło:

1. **Wykryj.** Pierwszy słaby sygnał (rozbieżność między sędzią a ludźmi) pojawił się 28 minut po zmianie, ale nie było na niego alertu. Incydent ogłoszono 54 godziny później, po skardze klientki.
2. **Ogranicz.** Narzędzie zwrotów wyłączono, a zmiany na koncie przełączono w tryb tylko do odczytu 12 minut po ogłoszeniu incydentu, zanim ktokolwiek znał przyczynę.
3. **Zachowaj dowody.** Pakiet dowodów ma ograniczony dostęp: cztery z sześciu jego elementów to dane wrażliwe.
4. **Oceń wpływ.** Potwierdzony wpływ (7 zwrotów, 6830 zł) jest podany osobno od populacji potencjalnie narażonej (9840 rozmów, 61 zwrotów bez sprawdzenia właściciela).
5. **Odzyskaj.** „Rollback wdrożony” nie dowodzi, że użytkownicy znowu dostają dobre wyniki. Dowodzi tego 41 odtworzonych przypadków i 12 godzin wydania canary.
6. **Powiadom.** Jeden obowiązek jest wciąż otwarty.
7. **Ucz się.** Postmortem wylicza opóźnienia decyzyjne. Największe to 52 godziny między alertem a decyzją.
8. **Zamień incydent w test.** Najmniejsza wierna reprodukcja i 40 pobliskich wariantów (do kogo należy karta × sformułowanie × kwota), z właścicielem, podpięte do bramki wydania i do monitora produkcyjnego.

### Ćwiczenie z artykułu

> Wybierz jedno narzędzie, którego używa wasz agent (zwrot, wysyłka maila, zmiana w koncie), i sprawdź w logach: czy widzisz tylko „narzędzie wywołane”, czy też rzeczywisty stan po działaniu? Czy ktoś ma przypisany ten sygnał i wie, co zrobić, gdy się zmieni? Jaki byłby pierwszy krok „ogranicz”, gdyby to narzędzie zaczęło działać źle?

1. Uruchom `python exercise/check_my_tool.py`. Przykład (`send_email`) ma luki we wszystkich trzech pytaniach: logi pokazują polecenie, a nie skutek; sygnał nie ma właściciela; nie ma kroku „ogranicz”, który ktokolwiek przećwiczył.
2. Otwórz `exercise/my_tool.json` i opisz jedno ze swoich narzędzi.

### Pliki

| Plik | Rola |
|---|---|
| `opskit.py` | Redakcja, percentyle, odchylenie od linii bazowej, tempo spalania budżetu |
| `generate_data.py`, `data/` | Przykładowe dane używane przez wszystkie skrypty (zawsze ta sama treść) |
| `traces.py` | Diagnoza po etapach, czas i koszt, redakcja, błędne ślady jako przypadki regresji |
| `command_vs_state.py` | Odpowiedź narzędzia a potwierdzony skutek, pięć pól jednego działania |
| `simple_counters.py` | Liczniki produktowe wokół wydania, właściciele i runbooki |
| `slo_error_budget.py` | SLI, SLO, budżety błędów, alerty spalania, koszt, zero tolerancji |
| `incident_response.py` | Osiem kroków na jednym incydencie, opóźnienia decyzyjne, warianty do testu regresji |
| `exercise/` | Ćwiczenie: sprawdź jedno narzędzie |
| `test_operations.py` | Testy jednostkowe |
