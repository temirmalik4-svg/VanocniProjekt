# Planovani smen v male nemocnici

Skolni projekt. Aplikace hleda pripustne rozpisy sluzeb lekaru.

## Spusteni

Na Windows staci otevrit `bin/spustit.bat`.

Nebo v prikazove radce z korene projektu:

```text
py -3 bin/spustit.py
```

Pripadne:

```text
python bin/spustit.py
```

Python 3 staci. Zadne dalsi knihovny se neinstaluji.

## Postup

1. Volba `1` nacte konfiguraci nemocnice, treba `config/vo1.json`.
2. Volba `2` nastavi rezim `BEZ_OMEZENI`, `LIMIT_N` nebo `TIMEOUT_X`.
3. Volba `3` spusti vypocet. Sam od sebe se nespusti.
4. Volba `4` ukaze historii behu.
5. Volba `5` ukonci aplikaci.
6. Behem vypoctu:
   - `s` ukaze stav procesu
   - `p` nebo jina klavesa vypocet pozastavi
   - `r` vypocet znovu spusti
   - `t` vypocet restartuje
   - `q` ukonci celou aplikaci
7. Po skonceni se vypise pocet nalezenych rozpisu, ukazka prvnich rozpisu a u kazdeho lekare pocet dennich a nocnich sluzeb.

Podrobnosti jsou v `doc/dokumentace.md`.

## Testy

```text
py -3 res/test_hledani.py
```
