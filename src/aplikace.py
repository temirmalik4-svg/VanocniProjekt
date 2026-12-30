# Hlavni ovladani aplikace. Vypocet se sam nespousti, ceka na uzivatele.

import os
import sys
import threading
import time
from queue import Empty, Queue

import databaze
import hledani
import konfigurace
import pravidla


KOREN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cesta_od_korene(cesta):
    if os.path.isabs(cesta):
        return cesta
    return os.path.join(KOREN, cesta)


def nacti_klavesy(fronta, konec):
    # Na Windows cteme klavesu hned, bez Enteru.
    if os.name == "nt":
        import msvcrt

        while not konec.is_set():
            if msvcrt.kbhit():
                znak = msvcrt.getwch()
                fronta.put(znak)
            time.sleep(0.05)
    else:
        while not konec.is_set():
            time.sleep(0.1)


def vypis_menu(nastaveni, nemocnice):
    print()
    print("=== Planovani smen ===")
    if nemocnice:
        print("Nemocnice:", nemocnice["nazev"])
    else:
        print("Nemocnice: zatim nenactena")
    print("Rezim:", nastaveni["rezim"])
    if nastaveni["rezim"] == "LIMIT_N":
        print("Limit N:", nastaveni["limit_n"])
    if nastaveni["rezim"] == "TIMEOUT_X":
        print("Timeout X:", nastaveni["timeout_s"], "s")
    print("Procesy:", nastaveni["pocet_procesu"])
    print()
    print("1 - nacist konfiguraci nemocnice")
    print("2 - nastavit rezim vypoctu")
    print("3 - spustit generovani")
    print("4 - ukazat historii behu")
    print("5 - konec")
    print()


def nastav_rezim(nastaveni):
    print("Rezimy: BEZ_OMEZENI, LIMIT_N, TIMEOUT_X")
    rezim = input("Novy rezim: ").strip().upper()
    if rezim not in ("BEZ_OMEZENI", "LIMIT_N", "TIMEOUT_X"):
        print("Tenhle rezim neznam.")
        return
    nastaveni["rezim"] = rezim
    if rezim == "LIMIT_N":
        nastaveni["limit_n"] = int(input("Zadej N: ").strip())
    if rezim == "TIMEOUT_X":
        nastaveni["timeout_s"] = float(input("Zadej pocet sekund: ").strip())
    print("Rezim je nastaveny.")


def nacti_konfiguraci(nastaveni):
    cesta = input("Cesta ke konfiguraci [" + nastaveni["konfigurace"] + "]: ").strip()
    if not cesta:
        cesta = nastaveni["konfigurace"]
    plna = cesta_od_korene(cesta)
    nemocnice = konfigurace.nacti_nemocnici(plna)
    nastaveni["konfigurace"] = cesta
    databaze.uloz_nemocnici(cesta_od_korene(nastaveni["databaze"]), nemocnice)
    print("Konfigurace je nactena:", nemocnice["nazev"])
    return nemocnice


def vypis_stav(vypocet, zacatek, pauza):
    print()
    print("--- aktualni stav ---")
    if pauza:
        print("Vypocet je pozastaveny.")
    else:
        print("Vypocet bezi.")
    print("Cas:", round(time.time() - zacatek, 1), "s")
    print("Nalezeno:", vypocet.pocet_nalezenych())
    for cislo in sorted(vypocet.stavy):
        stav = vypocet.stavy[cislo]
        print(
            "Proces",
            cislo,
            "| zkontrolovano:",
            stav["zkontrolovano"],
            "| nalezeno:",
            stav["nalezeno"],
            "|",
            stav["popis"],
        )
    print("---------------------")


def limit_pro_rezim(nastaveni):
    if nastaveni["rezim"] == "LIMIT_N":
        return nastaveni["limit_n"]
    return None


def parametr_behu(nastaveni):
    if nastaveni["rezim"] == "LIMIT_N":
        return str(nastaveni["limit_n"])
    if nastaveni["rezim"] == "TIMEOUT_X":
        return str(nastaveni["timeout_s"])
    return ""


def uloz_nove_rozpisy(nastaveni, beh_id, nemocnice, nove, uz_ulozeno):
    db = cesta_od_korene(nastaveni["databaze"])
    davka = []
    for zprava in nove:
        if zprava["typ"] == "chyba":
            text = "Proces " + str(zprava["proces"]) + " skoncil chybou: " + zprava["text"]
            print(text)
            databaze.zapis_udalost(db, beh_id, "hlavni", text)
            continue
        if zprava["poradi"] in uz_ulozeno:
            continue
        obsah = pravidla.text_rozpisu(nemocnice, zprava["rozpis"])
        davka.append((zprava["poradi"], obsah))
        uz_ulozeno.add(zprava["poradi"])
    databaze.uloz_rozpisy(db, beh_id, davka)
    return uz_ulozeno


def spust_vypocet(nastaveni, nemocnice):
    db = cesta_od_korene(nastaveni["databaze"])
    beh_id = databaze.zaloz_beh(db, nemocnice["nazev"], nastaveni["rezim"], parametr_behu(nastaveni))
    databaze.zapis_udalost(db, beh_id, "hlavni", "Vypocet spusten")

    vypocet = hledani.Vypocet(nemocnice, nastaveni["pocet_procesu"], limit_pro_rezim(nastaveni))
    vypocet.start()

    klavesy = Queue()
    konec_klaves = threading.Event()
    vlakno = threading.Thread(target=nacti_klavesy, args=(klavesy, konec_klaves))
    vlakno.daemon = True
    vlakno.start()

    print()
    print("Generovani bezi.")
    print("s = stav, p nebo jina klavesa = pauza, r = pokracovat, t = restart, q = konec")

    zacatek = time.time()
    pauza = False
    uz_ulozeno = set()
    duvod = "hotovo"
    restart = False
    ukoncit_aplikaci = False
    bezici_cas = 0
    posledni_mereni = time.time()
    posledni_vypis = 0
    cas_vypisu = 0

    try:
        while True:
            ted = time.time()
            if not pauza:
                bezici_cas += ted - posledni_mereni
            posledni_mereni = ted

            # Klavesy a cas kontrolujeme driv, nez se uklada dalsi davka rozpisu.
            try:
                znak = klavesy.get_nowait()
            except Empty:
                znak = None

            if znak:
                znak = znak.lower()
                if znak == "s":
                    vypis_stav(vypocet, zacatek, pauza)
                elif znak == "r":
                    if pauza:
                        vypocet.pokracuj()
                        pauza = False
                        posledni_mereni = time.time()
                        databaze.nastav_stav_behu(db, beh_id, "bezi")
                        databaze.zapis_udalost(db, beh_id, "hlavni", "Vypocet pokracuje")
                        print("Vypocet znovu bezi.")
                elif znak == "t":
                    restart = True
                    duvod = "ukonceno"
                    databaze.zapis_udalost(db, beh_id, "hlavni", "Uzivatel zadal restart")
                    break
                elif znak == "q":
                    ukoncit_aplikaci = True
                    duvod = "ukonceno"
                    databaze.zapis_udalost(db, beh_id, "hlavni", "Uzivatel ukoncil aplikaci")
                    print("Aplikace se ukoncuje.")
                    break
                elif znak == "h":
                    print("s=stav, p=pauza, r=pokracovat, t=restart, q=konec")
                else:
                    # Zadani chce, aby sla pauza vyvolat i jinou klavesou.
                    if not pauza:
                        vypocet.pozastav()
                        pauza = True
                        databaze.nastav_stav_behu(db, beh_id, "pauza")
                        databaze.zapis_udalost(db, beh_id, "hlavni", "Vypocet pozastaven")
                        print("Pauza. Pro pokracovani stiskni r, pro stav s.")

            if nastaveni["rezim"] == "TIMEOUT_X" and bezici_cas >= nastaveni["timeout_s"]:
                duvod = "timeout"
                vypocet.ukonci()
                databaze.zapis_udalost(db, beh_id, "hlavni", "Vyprsel casovy limit")
                print("Vyprsel casovy limit.")
                break

            nove = vypocet.sber(40)
            uz_ulozeno = uloz_nove_rozpisy(nastaveni, beh_id, nemocnice, nove, uz_ulozeno)

            if vypocet.pocet_nalezenych() != posledni_vypis and (ted - cas_vypisu) >= 0.5:
                print("Nalezeno rozpisu:", vypocet.pocet_nalezenych())
                posledni_vypis = vypocet.pocet_nalezenych()
                cas_vypisu = ted

            if nastaveni["rezim"] == "LIMIT_N" and vypocet.pocet_nalezenych() >= nastaveni["limit_n"]:
                duvod = "hotovo"
                vypocet.ukonci()
                databaze.zapis_udalost(db, beh_id, "hlavni", "Dosazen limit N")
                break

            if vypocet.je_hotovo():
                nove = vypocet.sber()
                uz_ulozeno = uloz_nove_rozpisy(nastaveni, beh_id, nemocnice, nove, uz_ulozeno)
                duvod = "hotovo"
                break

            time.sleep(0.05)
    finally:
        konec_klaves.set()
        vypocet.ukonci()
        # Po zastaveni jeste dobereme rozpisy, ktere procesy stihly poslat.
        konec_sberu = time.time() + 2
        while time.time() < konec_sberu:
            nove = vypocet.sber(80)
            uz_ulozeno = uloz_nove_rozpisy(nastaveni, beh_id, nemocnice, nove, uz_ulozeno)
            if vypocet.je_hotovo():
                break
            time.sleep(0.05)
        vypocet.uklid()

    databaze.ukonci_beh(db, beh_id, duvod, vypocet.pocet_nalezenych())
    databaze.zapis_udalost(db, beh_id, "hlavni", "Vypocet skoncil: " + duvod)

    print()
    print("Konec vypoctu. Nalezeno rozpisu:", vypocet.pocet_nalezenych())
    ukazka = vypocet.rozpisy[:3]
    for zprava in ukazka:
        print()
        print("Rozpis", zprava["poradi"])
        print(pravidla.text_rozpisu(nemocnice, zprava["rozpis"]))
        print(pravidla.statistika_rozpisu(nemocnice, zprava["rozpis"]))

    if vypocet.pocet_nalezenych() == 0:
        print("Nepodarilo se najit zadny pripustny rozpis.")

    if ukoncit_aplikaci:
        sys.exit(0)

    return restart


def ukaz_historii(nastaveni):
    db = cesta_od_korene(nastaveni["databaze"])
    behy = databaze.nacti_behy(db)
    if not behy:
        print("Zatim neni ulozeny zadny beh.")
        return
    for beh in behy:
        print(
            "Beh",
            beh[0],
            "|",
            beh[1],
            "|",
            beh[3],
            "|",
            beh[4],
            "|",
            beh[5],
            "| nalezeno:",
            beh[6],
        )
    volba = input("Cislo behu pro udalosti (Enter = zpet): ").strip()
    if not volba:
        return
    beh_id = int(volba)
    for udalost in databaze.nacti_udalosti(db, beh_id):
        print(udalost[0], "|", udalost[1], "|", udalost[2])


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    nastaveni = konfigurace.nacti_nastaveni(cesta_od_korene("config/nastaveni.json"))
    databaze.priprav_databazi(cesta_od_korene(nastaveni["databaze"]))
    nemocnice = None

    print("Aplikace pro planovani smen.")
    print("Vypocet se spusti az po zvoleni polozky 3.")

    while True:
        vypis_menu(nastaveni, nemocnice)
        volba = input("Volba: ").strip()
        try:
            if volba == "1":
                nemocnice = nacti_konfiguraci(nastaveni)
            elif volba == "2":
                nastav_rezim(nastaveni)
            elif volba == "3":
                if nemocnice is None:
                    print("Nejdriv nacti konfiguraci.")
                    continue
                while True:
                    restart = spust_vypocet(nastaveni, nemocnice)
                    if not restart:
                        break
                    print("Restartuji vypocet.")
            elif volba == "4":
                ukaz_historii(nastaveni)
            elif volba == "5":
                print("Konec.")
                break
            else:
                print("Neznama volba.")
        except ValueError as chyba:
            print("Chyba:", chyba)
        except OSError as chyba:
            print("Chyba pri praci se souborem:", chyba)
