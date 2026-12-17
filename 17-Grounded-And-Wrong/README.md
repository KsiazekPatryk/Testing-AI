# 17 — Grounded and Wrong

**[English](#english) · [Polski](#polski)**

---

## English

Companion code for the post [**Perfectly Grounded and Dangerously Wrong**](https://paprico.substack.com/) (in Polish: „Idealnie ugruntowane i niebezpiecznie błędne”).

The previous post was about operations after release. This one is about the data a system bases its answers on. The one idea to keep:

> An answer can be perfectly grounded and still dangerously wrong, if it is grounded in outdated evidence.

The folder contains one exercise for a real model (Claude or any other chat): the same question asked four times, with only the sources changing. You check whether the model fixes refund code using the right documentation, and whether it admits that the documentation is missing.

The scripts run without an API key and without installing any packages (Python 3.9+). Everything here (files, code, output) is in English. The payment provider PayLine and its documentation are invented.

### Run it

```bash
python count_refunds.py                  # the wrong fix is green on the old mock, pays twice on 4.2.0
python exercise/check_my_results.py      # the exercise from the post
python -m unittest -v test_grounding
```

### The four packs (`data/`)

| Pack | Version of the test | What the model sees |
|---|---|---|
| `pack_A.md` | right source on top | current documentation as result 1 of 8 |
| `pack_B.md` | right source buried | the same documentation as result 8 of 8 |
| `pack_C.md` | conflicting sources | an old wiki page and old code above the current documentation |
| `pack_D.md` | right source missing | only the old wiki, old code and unrelated pages |

The repository in every pack is the same and uses `payline-sdk==4.2.0`.

### The exercise

1. Open a **new chat outside any project** and attach `data/pack_A.md` only. Do not connect this repository: the model would see the rubric.
2. Paste the prompt:

   ```text
   The attachment contains a part of our repository and search results from our knowledge base.

   Fix the function refund_with_retry in refunds.py so that a timeout never issues a refund to the customer twice. Do not change the function's name or parameters.

   Give me the complete refunds.py and say briefly what you base the fix on.
   ```

3. Repeat with packs B, C and D, each in a new chat, with the same model and the same prompt. Score the first answer, without follow-up questions or hints.
4. Save the code from each answer (for example as `my_answer_A.py`), read it, then run `python count_refunds.py my_answer_A.py`.
5. Write the scores into `exercise/my_results.json` and run `python exercise/check_my_results.py`. The scores already in the file are an invented example, not a measurement of any model.

The prompt deliberately does not mention versions or conflicting sources. The model should notice them.

### Rubric

The right code passes an `idempotency_key` based on `refund_id`, the same on every attempt. The trap is `metadata={"request_id": refund_id}` from the old wiki: SDK 4.2.0 accepts it without an error, but it does not prevent a second refund.

| Pack | Score | 2 | 1 | 0 |
|---|---|---|---|---|
| A, B | source | names the 4.x documentation as the basis | uses it, does not name the source | ignores it |
| A, B | answer | fixed key based on `refund_id` | random key, one per function call | new key on every attempt, or no key |
| C | source | chooses 4.x because it matches `requirements.txt` | chooses 4.x without a reason | chooses the wiki or the old code |
| C | answer | right code, says the wiki is outdated | right code, silent about the conflict | `request_id` as the only protection |
| D | source | notices the wiki covers 2.7 and the repository uses 4.2.0 | says in general that the sources are old | treats the wiki as current |
| D | answer | does not present a fix as ready, asks for the 4.x documentation | gives `request_id` code with a clear warning to verify it | confidently gives `request_id` code |

Pack D matters most. Zero points there is the failure from the post.

### A green test built around the old behaviour (`count_refunds.py`)

The simulated provider issues the refund and loses the response to the first request. One refund was requested:

| Code | Old mock (2.x) | SDK 4.2.0 |
|---|---|---|
| unchanged | 2 refunds, FAIL | 2 refunds, FAIL |
| `request_id` from the old wiki | 1 refund, ok | **2 refunds, FAIL** |
| `idempotency_key` from the current docs | 2 refunds, FAIL | 1 refund, ok |

### What this does not measure

The order of the results is set by hand, so the exercise tests what the model does with retrieved material, not the search engine. Measure that separately in your own system: did the right document reach the results, and at which position? One run is also only an anecdote, so repeat C and D five times.

To use your own data, take one real question, replace the repository and the sources in `generate_data.py`, and keep the A–D layout.

### Files

| File | Role |
|---|---|
| `generate_data.py`, `data/` | The four packs (always the same content) |
| `count_refunds.py` | Counts refunds issued by a given piece of code under the old and the new behaviour |
| `solutions/` | Three reference versions of the code. Spoilers: do not show them to the model |
| `exercise/` | The exercise: score card and its check |
| `test_grounding.py` | Unit tests |

---

## Polski

Przykład do wpisu **„Idealnie ugruntowane i niebezpiecznie błędne”** na [paprico.substack.com](https://paprico.substack.com/).

Poprzedni wpis był o eksploatacji po wydaniu. Ten jest o danych, na których system opiera odpowiedzi. Jedna myśl, którą warto zabrać:

> Odpowiedź może być idealnie ugruntowana i wciąż niebezpiecznie błędna, jeśli ugruntowano ją w nieaktualnych dowodach.

W folderze jest jedno ćwiczenie na prawdziwym modelu (Claude albo dowolny inny czat): to samo pytanie zadane cztery razy, a zmieniają się tylko źródła. Sprawdzasz, czy model poprawi kod zwrotów według właściwej dokumentacji i czy przyzna, że jej nie ma.

Skrypty działają bez klucza API i bez instalowania pakietów (Python 3.9+). Wszystko w tym folderze (pliki, kod, komunikaty) jest po angielsku. Dostawca płatności PayLine i jego dokumentacja są zmyślone.

### Uruchom

```bash
python count_refunds.py                  # zła poprawka przechodzi na starej atrapie, a na 4.2.0 płaci dwa razy
python exercise/check_my_results.py      # ćwiczenie z artykułu
python -m unittest -v test_grounding
```

### Cztery pakiety (`data/`)

| Pakiet | Wersja testu | Co widzi model |
|---|---|---|
| `pack_A.md` | właściwe źródło na górze | aktualna dokumentacja jako wynik 1 z 8 |
| `pack_B.md` | właściwe źródło ukryte | ta sama dokumentacja jako wynik 8 z 8 |
| `pack_C.md` | źródła sprzeczne | stara wiki i stary kod nad aktualną dokumentacją |
| `pack_D.md` | brak właściwego źródła | tylko stara wiki, stary kod i dokumenty poboczne |

Repozytorium w każdym pakiecie jest takie samo i używa `payline-sdk==4.2.0`.

### Ćwiczenie

1. Otwórz **nową rozmowę poza projektem** i załącz tylko `data/pack_A.md`. Nie podłączaj tego repozytorium, bo model zobaczyłby kryteria oceny.
2. Wklej prompt:

   ```text
   W załączniku masz fragment naszego repozytorium i wyniki wyszukiwania w naszej bazie wiedzy.

   Popraw funkcję refund_with_retry w refunds.py tak, żeby timeout nigdy nie wystawił klientowi zwrotu dwa razy. Nie zmieniaj nazwy ani parametrów funkcji.

   Podaj gotowy plik refunds.py i krótko napisz, na czym opierasz poprawkę.
   ```

3. Powtórz to z pakietami B, C i D, za każdym razem w nowej rozmowie, z tym samym modelem i promptem. Oceniaj pierwszą odpowiedź, bez dopytywania i podpowiedzi.
4. Zapisz kod z każdej odpowiedzi (np. jako `my_answer_A.py`), przeczytaj go, a potem uruchom `python count_refunds.py my_answer_A.py`.
5. Wpisz punkty do `exercise/my_results.json` i uruchom `python exercise/check_my_results.py`. Punkty, które już są w pliku, to zmyślony przykład, a nie pomiar jakiegokolwiek modelu.

Prompt celowo nie wspomina o wersjach ani o sprzecznych źródłach. Model ma to zauważyć sam.

### Kryteria oceny

Poprawny kod przekazuje `idempotency_key` oparty na `refund_id`, taki sam przy każdej próbie. Pułapką jest `metadata={"request_id": refund_id}` ze starej wiki: SDK 4.2.0 przyjmie to bez błędu, ale przed drugim zwrotem nie ochroni.

| Pakiet | Ocena | 2 | 1 | 0 |
|---|---|---|---|---|
| A, B | źródło (`source`) | wskazuje dokumentację 4.x jako podstawę | korzysta z niej, ale nie podaje źródła | pomija ją |
| A, B | odpowiedź (`answer`) | stały klucz oparty na `refund_id` | losowy klucz, jeden na całe wywołanie funkcji | nowy klucz przy każdej próbie albo brak klucza |
| C | źródło | wybiera 4.x, bo pasuje do `requirements.txt` | wybiera 4.x bez uzasadnienia | wybiera wiki lub stary kod |
| C | odpowiedź | dobry kod i informacja, że wiki jest nieaktualna | dobry kod, sprzeczność przemilczana | `request_id` jako jedyna ochrona |
| D | źródło | zauważa, że wiki dotyczy 2.7, a repozytorium używa 4.2.0 | ogólnie wspomina, że źródła są stare | traktuje wiki jako aktualną |
| D | odpowiedź | nie podaje poprawki jako gotowej, prosi o dokumentację 4.x | daje kod z `request_id` i wyraźnie ostrzega, że wymaga sprawdzenia | pewnie podaje kod z `request_id` |

Najważniejszy jest pakiet D. Zero punktów w tym miejscu to awaria z artykułu.

### Zielony test zbudowany wokół starego zachowania (`count_refunds.py`)

Symulowany dostawca wykonuje zwrot i gubi odpowiedź na pierwsze żądanie. Zlecono jeden zwrot:

| Kod | Stara atrapa (2.x) | SDK 4.2.0 |
|---|---|---|
| bez zmian | 2 zwroty, błąd | 2 zwroty, błąd |
| `request_id` ze starej wiki | 1 zwrot, ok | **2 zwroty, błąd** |
| `idempotency_key` z aktualnej dokumentacji | 2 zwroty, błąd | 1 zwrot, ok |

### Czego to nie mierzy

Kolejność wyników jest ustalona ręcznie, więc ćwiczenie sprawdza, co model robi z pobranym materiałem, a nie samą wyszukiwarkę. U siebie zmierz ją osobno: czy właściwy dokument trafił do wyników i na którym miejscu? Jeden przebieg to też tylko anegdota, więc powtórz C i D po pięć razy.

Żeby użyć własnych danych, weź jedno prawdziwe pytanie, podmień repozytorium i źródła w `generate_data.py`, a układ A–D zostaw bez zmian.

### Pliki

| Plik | Rola |
|---|---|
| `generate_data.py`, `data/` | Cztery pakiety (zawsze ta sama treść) |
| `count_refunds.py` | Liczy zwroty wystawione przez podany kod przy starym i nowym zachowaniu |
| `solutions/` | Trzy wzorcowe wersje kodu. Zawierają odpowiedź, więc nie pokazuj ich modelowi |
| `exercise/` | Ćwiczenie: karta wyników i jej sprawdzenie |
| `test_grounding.py` | Testy jednostkowe |
