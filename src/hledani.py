# Hledani rozpisu. Hlavni proces rozdeli praci, pracovnici hledaji sami.

import itertools
import time
from multiprocessing import Process, Queue, Event, Value, Lock

from pravidla import (
    kandidati_pro_slot,
    kopie_rozpisu,
    potreba_smeny,
    prazdny_rozpis,
    seznam_slotu,
    nemocnice_jde_obsadit,
    zkontroluj_castecne,
    zkontroluj_cely_rozpis,
    zkontroluj_povinne,
)


def mozne_kombinace(config, rozpis, pozice):
    sloty = seznam_slotu(config)
    den, smena = sloty[pozice]
    potreba = potreba_smeny(config, den, smena)
    kandidati = kandidati_pro_slot(config, rozpis, den, smena)
    if potreba == 0:
        return [()]
    if len(kandidati) < potreba:
        return []
    return list(itertools.combinations(kandidati, potreba))


def pridej_kombinaci(rozpis, config, pozice, kombinace):
    den, smena = seznam_slotu(config)[pozice]
    rozpis[den][smena] = list(kombinace)


def priprav_ukoly(config, cilovy_pocet):
    # Rozsirujeme zacatek rozpisu, dokud nemame dost ruznych zacatku pro procesy.
    if not nemocnice_jde_obsadit(config):
        return []

    sloty = seznam_slotu(config)
    ukoly = [{"rozpis": prazdny_rozpis(config), "pozice": 0}]

    while len(ukoly) < cilovy_pocet:
        dalsi = []
        for ukol in ukoly:
            if ukol["pozice"] >= len(sloty):
                dalsi.append(ukol)
                continue
            for kombinace in mozne_kombinace(config, ukol["rozpis"], ukol["pozice"]):
                novy = kopie_rozpisu(ukol["rozpis"])
                pridej_kombinaci(novy, config, ukol["pozice"], kombinace)
                den, smena = sloty[ukol["pozice"]]
                if zkontroluj_castecne(config, novy, den, smena) is None:
                    dalsi.append({"rozpis": novy, "pozice": ukol["pozice"] + 1})
        if not dalsi:
            return ukoly
        # Kdyby se ukolu udelalo prilis moc, dal uz nerozdelujeme.
        if len(dalsi) > max(cilovy_pocet * 10, 80):
            return dalsi
        ukoly = dalsi
    return ukoly


def cekej_kdyz_pauza(pauza, stop):
    while pauza.is_set():
        if stop.is_set():
            return False
        time.sleep(0.05)
    return not stop.is_set()


def hledej_od_ukolu(config, ukol, vysledky, pauza, stop, nalezeno, zamek, limit, cislo_procesu, stav):
    sloty = seznam_slotu(config)
    pocitadlo = {"zkontrolovano": 0, "nalezeno": 0}

    def posli_stav(popis):
        stav.put(
            {
                "proces": cislo_procesu,
                "zkontrolovano": pocitadlo["zkontrolovano"],
                "nalezeno": pocitadlo["nalezeno"],
                "popis": popis,
            }
        )

    def krok(rozpis, pozice):
        if not cekej_kdyz_pauza(pauza, stop):
            return
        if limit is not None and nalezeno.value >= limit:
            return

        pocitadlo["zkontrolovano"] += 1
        if pocitadlo["zkontrolovano"] % 40 == 0:
            if pozice < len(sloty):
                den, smena = sloty[pozice]
                posli_stav(den + " " + smena)
            else:
                posli_stav("kontrola hotoveho rozpisu")

        if pozice >= len(sloty):
            if zkontroluj_cely_rozpis(config, rozpis) is None and zkontroluj_povinne(config, rozpis) is None:
                with zamek:
                    if limit is not None and nalezeno.value >= limit:
                        return
                    nalezeno.value += 1
                    poradi = nalezeno.value
                pocitadlo["nalezeno"] += 1
                vysledky.put({"typ": "rozpis", "poradi": poradi, "rozpis": kopie_rozpisu(rozpis)})
                posli_stav("nasel rozpis")
            return

        for kombinace in mozne_kombinace(config, rozpis, pozice):
            if stop.is_set():
                return
            if limit is not None and nalezeno.value >= limit:
                return
            novy = kopie_rozpisu(rozpis)
            pridej_kombinaci(novy, config, pozice, kombinace)
            den, smena = sloty[pozice]
            if zkontroluj_castecne(config, novy, den, smena) is None:
                krok(novy, pozice + 1)

    posli_stav("zacina")
    krok(kopie_rozpisu(ukol["rozpis"]), ukol["pozice"])
    posli_stav("hotovo")


def pracovnik(cislo_procesu, ukoly, vysledky, stav, pauza, stop, nalezeno, zamek, limit, config):
    try:
        while not stop.is_set():
            if not cekej_kdyz_pauza(pauza, stop):
                break
            try:
                ukol = ukoly.get(timeout=0.2)
            except Exception:
                continue
            if ukol is None:
                break
            hledej_od_ukolu(
                config, ukol, vysledky, pauza, stop, nalezeno, zamek, limit, cislo_procesu, stav
            )
        vysledky.put({"typ": "konec", "proces": cislo_procesu})
    except Exception as chyba:
        vysledky.put({"typ": "chyba", "proces": cislo_procesu, "text": str(chyba)})
        vysledky.put({"typ": "konec", "proces": cislo_procesu})


class Vypocet:
    def __init__(self, config, pocet_procesu, limit):
        self.config = config
        self.pocet_procesu = pocet_procesu
        self.limit = limit
        self.ukoly = Queue()
        self.vysledky = Queue()
        self.stav_fronta = Queue()
        self.pauza = Event()
        self.stop = Event()
        self.nalezeno = Value("i", 0)
        self.zamek = Lock()
        self.procesy = []
        self.hotove_procesy = 0
        self.stavy = {}
        self.rozpisy = []
        self.bezici = False

    def start(self):
        self.bezici = True
        ukoly = priprav_ukoly(self.config, self.pocet_procesu)
        for ukol in ukoly:
            self.ukoly.put(ukol)
        for _ in range(self.pocet_procesu):
            self.ukoly.put(None)

        for cislo in range(1, self.pocet_procesu + 1):
            proces = Process(
                target=pracovnik,
                args=(
                    cislo,
                    self.ukoly,
                    self.vysledky,
                    self.stav_fronta,
                    self.pauza,
                    self.stop,
                    self.nalezeno,
                    self.zamek,
                    self.limit,
                    self.config,
                ),
            )
            proces.start()
            self.procesy.append(proces)
            self.stavy[cislo] = {
                "zkontrolovano": 0,
                "nalezeno": 0,
                "popis": "ceka na ukol",
            }

    def pozastav(self):
        self.pauza.set()

    def pokracuj(self):
        self.pauza.clear()

    def ukonci(self):
        self.stop.set()
        self.pauza.clear()

    def sber(self, max_zprav=None):
        # Vybereme vsechno, co procesy mezitim poslaly.
        while True:
            try:
                zprava = self.stav_fronta.get_nowait()
            except Exception:
                break
            cislo = zprava["proces"]
            self.stavy[cislo] = {
                "zkontrolovano": zprava["zkontrolovano"],
                "nalezeno": zprava["nalezeno"],
                "popis": zprava["popis"],
            }

        nove = []
        pocet = 0
        while max_zprav is None or pocet < max_zprav:
            try:
                zprava = self.vysledky.get_nowait()
            except Exception:
                break
            pocet += 1
            if zprava["typ"] == "rozpis":
                self.rozpisy.append(zprava)
                nove.append(zprava)
            elif zprava["typ"] == "konec":
                self.hotove_procesy += 1
            elif zprava["typ"] == "chyba":
                nove.append(zprava)
        return nove

    def je_hotovo(self):
        return self.hotove_procesy >= self.pocet_procesu

    def pocet_nalezenych(self):
        return len(self.rozpisy)

    def uklid(self):
        self.ukonci()
        for proces in self.procesy:
            proces.join(timeout=2)
            if proces.is_alive():
                proces.terminate()
                proces.join(timeout=1)
        self.bezici = False


def spocitej_vsechny(config, limit=None):
    # Pomocna funkce pro testy. Hleda bez dalsich procesu.
    nalezene = []
    if not nemocnice_jde_obsadit(config):
        return nalezene

    def krok(rozpis, pozice, sloty):
        if limit is not None and len(nalezene) >= limit:
            return
        if pozice >= len(sloty):
            if zkontroluj_cely_rozpis(config, rozpis) is None:
                nalezene.append(kopie_rozpisu(rozpis))
            return
        for kombinace in mozne_kombinace(config, rozpis, pozice):
            novy = kopie_rozpisu(rozpis)
            pridej_kombinaci(novy, config, pozice, kombinace)
            den, smena = sloty[pozice]
            if zkontroluj_castecne(config, novy, den, smena) is None:
                krok(novy, pozice + 1, sloty)

    krok(prazdny_rozpis(config), 0, seznam_slotu(config))
    return nalezene
