# Planovani smen v male nemocnici

- Autor: Temirmalik Bakridinov
- Trida: c4b
- Datum: 26. 12. 2026
- Kontakt: bakridinov@spsejecna.cz
- Skola: SPSE Jecna
- Projekt: Vanocni projekt z programovani

## 1. Pozadavky

Aplikace ma pomoct s planovanim sluzeb v male nemocnici. Nemocnice se muzou lisit poctem lekaru, kvalifikaci, smenami i pravidly. Proto se vstup bere z konfiguracniho souboru, ne z kodu.

### Funkcni pozadavky

- Nacist konfiguraci nemocnice.
- Hledat rozpisy ve trech rezimech:
  - `BEZ_OMEZENI` najde vsechny pripustne rozpisy
  - `LIMIT_N` najde nejvyse N rozpisu
  - `TIMEOUT_X` hleda nejvyse X sekund
- Vypocet se po zapnuti aplikace nespusti sam.
- Behem vypoctu jde zobrazit stav, vypocet pozastavit, znovu spustit, restartovat a ukoncit.
- Nalezene rozpisy a prubeh behu se ukladaji do databaze.
- U nalezeneho rozpisu se vypise, kolik dennich a nocnich sluzeb ma kazdy lekar.

### Co aplikace neresi

Pravidla jsou pro skolni projekt zjednodusena. Nejde o skutecny nemocnicni system a pravidla nemusi odpovidat pracovnim predpisum.

## 2. Architektura

Program je rozdeleny na jednoduche casti:

- `src/aplikace.py` - menu a ovladani
- `src/konfigurace.py` - nacteni a kontrola JSON
- `src/pravidla.py` - kontrola rozpisu
- `src/hledani.py` - backtracking a paralelni procesy
- `src/databaze.py` - SQLite

```mermaid
flowchart TD
    uzivatel[Uzivatel] --> aplikace[aplikace.py]
    aplikace --> konfigurace[konfigurace.py]
    aplikace --> hledani[hledani.py]
    aplikace --> databaze[(SQLite)]
    hledani --> pravidla[pravidla.py]
    hledani --> proces1[Proces 1]
    hledani --> proces2[Proces 2]
    proces1 --> pravidla
    proces2 --> pravidla
```

Pouzity postup hledani je backtracking. Rozpis se sklada po smenach. Kdyz nektere pravidlo neplati, program se vrati a zkusi jinou moznost.

Paralelizace: hlavni proces pripravi ruzne zacatky rozpisu a kazdy pracovni proces dostane jine ukoly. Procesy spolu nesdili rozpracovany rozpis. Posilaji si jen ukoly, nalezene rozpisy a stav.

Synchronizace:

- `Queue` prenasi ukoly a vysledky
- `Event` rika procesum, jestli maji bezet, nebo cekat pri pauze
- `Lock` a `Value` hlidaji spolecny pocet nalezenych rozpisu v rezimu `LIMIT_N`

## 3. Beh aplikace

```mermaid
sequenceDiagram
    participant U as Uzivatel
    participant A as Aplikace
    participant P as Procesy
    participant D as Databaze

    U->>A: nacte konfiguraci
    A->>D: ulozi lekare a smeny
    U->>A: spusti generovani
    A->>P: rozda ukoly
    U->>A: stiskne klavesu pro pauzu
    A->>P: pozastavi hledani
    U->>A: stiskne r
    A->>P: hledani pokracuje
    P->>A: posle nalezeny rozpis
    A->>D: ulozi rozpis a udalost
    P->>A: procesy skonci
    A->>U: vypise vysledek
```

Typicky beh:

1. Uzivatel zapne aplikaci.
2. Nacte konfiguraci.
3. Nastavi rezim.
4. Spusti generovani.
5. Behem vypoctu muze zmacknout `s` a podivat se, co dela kazdy proces.
6. Po skonceni aplikace vypise pocet rozpisu a ukazku prvnich nalezenych rozpisu.

## 4. Rozhrani, zavislosti a licence

Aplikace bezi v konzoli. Nepouziva zadnou knihovnu treti strany.

Pouzite casti standardni knihovny Pythonu:

- `json` - konfigurace
- `sqlite3` - databaze
- `multiprocessing` - paralelni procesy
- `threading` - cteni klaves behem vypoctu
- `itertools` - kombinace lekaru na smene

Python je pod licenci PSF. Vlastni kod je skolni projekt autora. Cizi zdrojovy kod v projektu neni, proto neni slozka `lib` ani `vendor`.

## 5. Konfigurace

Hlavni nastaveni je v `config/nastaveni.json`:

- `konfigurace` - vychozi soubor nemocnice
- `databaze` - cesta k SQLite souboru
- `rezim` - `BEZ_OMEZENI`, `LIMIT_N` nebo `TIMEOUT_X`
- `limit_n` - pocet rozpisu pro rezim `LIMIT_N`
- `timeout_s` - cas v sekundach pro rezim `TIMEOUT_X`
- `pocet_procesu` - pocet pracovnich procesu, nejmene 2

Konfigurace nemocnice je taky JSON. Obsahuje:

- `nazev`
- `dny`
- `smeny` s poctem lekaru na smene
- volitelne `vyjimky_potreby`, kdyz ma nektery den jiny pocet lekaru
- `lekari`
- `pravidla`

U lekare jde nastavit:

- `jmeno`
- `kvalifikace`
- `nedostupne_dny`
- `nedostupne` pro konkretni den a smenu
- `jen_smeny`
- `max_smen`

Podporovana pravidla:

- `max_smen_na_den`
- `po_nocni_ne_dalsi_denni`
- `min_kvalifikace`
- `nesmi_spolu`
- `jen_spolu_s`
- `ne_dve_stejne_po_sobe`
- `musi_mit_jednu_z`

Ukazky jsou v `config/vo1.json`, `config/vo2.json`, `config/vo3.json`, `config/vo4.json` a `config/r5x.json`.

## 6. Instalace a spusteni

1. Na pocitaci musi byt Python 3.
2. Otevrit koren projektu.
3. Spustit `bin/spustit.bat`, nebo `py -3 bin/spustit.py`.

Vyvojove prostredi neni potreba. Databaze se pri prvnim spusteni vytvori sama v `data/smeny.db`.

## 7. Chybove stavy

- Chybejici nebo spatny JSON: aplikace vypise chybu a vrati se do menu.
- Neznamy lekar nebo smena v pravidlech: konfigurace se nenacte.
- Malo lekaru na nektery den: hledani hned skonci a nenajde zadny rozpis.
- Rezim `TIMEOUT_X`: po vyprseni casu se vypocet zastavi a ulozi se stav `timeout`.
- Ukonceni klavesou `q`: procesy se zastavi a aplikace skonci.

## 8. Testovani

Testy jsou v `res/test_hledani.py`.

Provedene kontroly:

- VO1 najde 128 rozpisu a kazdy projde kontrolou pravidel.
- R5X nenajde zadny rozpis, protoze v patek zustanou jen dva lekari a na denni i nocni smenu jsou potreba dva lekari.
- Schvalne spatny rozpis, kde Adam slouzi denni i nocni smenu, kontrola odmitne.
- U VO2 nalezene rozpisy dodrzi pravidlo, ze David ma pondelni denni, nebo uterni nocni sluzbu.

Paralelni beh byl overeny zvlast: VO1 nasel 128 rozpisu, R5X nenasel zadny, VO3 a VO4 nasly pozadovany omezeny pocet.

## 9. Verze a zname problemy

Verze 0.1:

- funguje nacitani konfigurace
- funguji tri rezimy vypoctu
- funguje pauza, stav, restart a ukonceni
- vysledky se ukladaji do SQLite

Otevrene problemy:

- Ukazka VO2 bere pravidlo o Davidovi jako pondelni denni, nebo uterni nocni sluzbu. V zadani je formulace s ranni a odpoledni sluzbou, takze presny vyznam muze ucitel upresnit.
- Ukazka VO4 je zjednodusena. Nektere pozadavky z ukazky jsou spis preference, ne tvrda pravidla.
- Pri hodne velkem vstupu muze hledani trvat dlouho. Pak je potreba pouzit `LIMIT_N` nebo `TIMEOUT_X`.
- Ovladani jednou klavesou behem vypoctu je udelane pro Windows.

## 10. Databaze

```mermaid
erDiagram
    BEHY ||--o{ ROZPISY : obsahuje
    BEHY ||--o{ UDALOSTI : obsahuje
    LEKARI {
        int id
        string jmeno
        string kvalifikace
    }
    SMENY {
        int id
        string nazev
        int potreba
    }
    BEHY {
        int id
        string zacatek
        string konec
        string nemocnice
        string rezim
        string parametr
        string stav
        int nalezeno
    }
    ROZPISY {
        int id
        int beh_id
        int poradi
        string obsah
    }
    UDALOSTI {
        int id
        int beh_id
        string cas
        string proces
        string zprava
    }
```

Omezeni:

- `lekari.jmeno` a `smeny.nazev` jsou unikatni
- `smeny.potreba` nesmi byt zaporna
- `behy.rezim` muze byt jen jeden ze tri povolenych rezimu
- `behy.stav` muze byt jen `bezi`, `pauza`, `hotovo`, `ukonceno` nebo `timeout`
- `rozpisy.poradi` musi byt vetsi nez 0
- rozpis i udalost musi patrit k existujicimu behu

Do databaze zapisuje jen hlavni proces. Pracovni procesy posilaji vysledky pres frontu.

## 11. Import a export

Vstupem je JSON konfigurace nemocnice. Vystupem jsou rozpisy ulozene v databazi a vypsane do konzole. U kazdeho vypsaneho rozpisu program ukaze, kolik dennich a nocnich sluzeb ma kazdy lekar.
