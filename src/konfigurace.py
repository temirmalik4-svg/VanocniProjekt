# Nacteni a kontrola konfigurace nemocnice.

import json
import os


POVINNE_KLICE = ["nazev", "dny", "smeny", "lekari", "pravidla"]


def nacti_json(cesta):
    if not os.path.isfile(cesta):
        raise ValueError("Soubor s konfiguraci neexistuje: " + cesta)

    with open(cesta, "r", encoding="utf-8") as soubor:
        try:
            data = json.load(soubor)
        except json.JSONDecodeError as chyba:
            raise ValueError("Konfigurace neni platny JSON: " + str(chyba))

    return data


def nacti_nastaveni(cesta):
    data = nacti_json(cesta)
    vychozi = {
        "konfigurace": "config/vo1.json",
        "databaze": "data/smeny.db",
        "rezim": "BEZ_OMEZENI",
        "limit_n": 10,
        "timeout_s": 30,
        "pocet_procesu": 2,
    }
    for klic in vychozi:
        if klic not in data:
            data[klic] = vychozi[klic]

    if data["rezim"] not in ("BEZ_OMEZENI", "LIMIT_N", "TIMEOUT_X"):
        raise ValueError("Neznamy rezim v nastaveni: " + str(data["rezim"]))
    if int(data["limit_n"]) < 1:
        raise ValueError("limit_n musi byt alespon 1.")
    if float(data["timeout_s"]) <= 0:
        raise ValueError("timeout_s musi byt vetsi nez 0.")
    if int(data["pocet_procesu"]) < 2:
        raise ValueError("pocet_procesu musi byt alespon 2, protoze hledani ma bezet paralelne.")

    data["limit_n"] = int(data["limit_n"])
    data["timeout_s"] = float(data["timeout_s"])
    data["pocet_procesu"] = int(data["pocet_procesu"])
    return data


def nacti_nemocnici(cesta):
    data = nacti_json(cesta)
    zkontroluj_nemocnici(data)
    return data


def zkontroluj_nemocnici(data):
    for klic in POVINNE_KLICE:
        if klic not in data:
            raise ValueError("V konfiguraci chybi klic: " + klic)

    if not data["dny"]:
        raise ValueError("Seznam dnu nesmi byt prazdny.")
    if not data["smeny"]:
        raise ValueError("Seznam smen nesmi byt prazdny.")
    if not data["lekari"]:
        raise ValueError("Seznam lekaru nesmi byt prazdny.")

    dny = data["dny"]
    if len(dny) != len(set(dny)):
        raise ValueError("Dny se v konfiguraci opakuji.")

    nazvy_smen = []
    for smena in data["smeny"]:
        if "nazev" not in smena or "potreba" not in smena:
            raise ValueError("Kazdna smena musi mit nazev a potreba.")
        if int(smena["potreba"]) < 0:
            raise ValueError("Potreba smeny nesmi byt zaporna.")
        nazvy_smen.append(smena["nazev"])
    if len(nazvy_smen) != len(set(nazvy_smen)):
        raise ValueError("Nazvy smen se opakuji.")

    jmena = []
    for lekar in data["lekari"]:
        if "jmeno" not in lekar:
            raise ValueError("Kazdy lekar musi mit jmeno.")
        jmena.append(lekar["jmeno"])
        for den in lekar.get("nedostupne_dny", []):
            if den not in dny:
                raise ValueError("Lekar " + lekar["jmeno"] + " ma neznamy den: " + den)
        for smena in lekar.get("jen_smeny", []):
            if smena not in nazvy_smen:
                raise ValueError("Lekar " + lekar["jmeno"] + " ma neznamou smenu: " + smena)
        if lekar.get("max_smen") is not None and int(lekar["max_smen"]) < 0:
            raise ValueError("max_smen u lekare " + lekar["jmeno"] + " nesmi byt zaporne.")
    if len(jmena) != len(set(jmena)):
        raise ValueError("Jmena lekaru se opakuji.")

    pravidla = data["pravidla"]
    if "max_smen_na_den" not in pravidla:
        raise ValueError("V pravidlech chybi max_smen_na_den.")
    if int(pravidla["max_smen_na_den"]) < 1:
        raise ValueError("max_smen_na_den musi byt alespon 1.")

    for dvojice in pravidla.get("nesmi_spolu", []):
        if len(dvojice) != 2:
            raise ValueError("Pravidlo nesmi_spolu musi obsahovat dve jmena.")
        for jmeno in dvojice:
            if jmeno not in jmena:
                raise ValueError("Pravidlo nesmi_spolu odkazuje na neznameho lekare: " + jmeno)

    for pravidlo in pravidla.get("jen_spolu_s", []):
        if pravidlo.get("lekar") not in jmena:
            raise ValueError("Pravidlo jen_spolu_s odkazuje na neznameho lekare.")
        for partner in pravidlo.get("partneri", []):
            if partner not in jmena:
                raise ValueError("Pravidlo jen_spolu_s ma neznameho partnera: " + partner)

    for pravidlo in pravidla.get("min_kvalifikace", []):
        if pravidlo.get("smena") not in nazvy_smen and pravidlo.get("smena") != "*":
            raise ValueError("Pravidlo min_kvalifikace ma neznamou smenu.")
        if int(pravidlo.get("pocet", 0)) < 1:
            raise ValueError("Pravidlo min_kvalifikace musi mit pocet alespon 1.")

    for vyjimka in data.get("vyjimky_potreby", []):
        if vyjimka.get("smena") not in nazvy_smen:
            raise ValueError("Vyjimka potreby ma neznamou smenu.")
        for den in vyjimka.get("dny", []):
            if den not in dny:
                raise ValueError("Vyjimka potreby ma neznamy den: " + den)
