# Kontrola, jestli rozpis dodrzuje pravidla z konfigurace.

def jmena_lekaru(config):
    vysledek = []
    for lekar in config["lekari"]:
        vysledek.append(lekar["jmeno"])
    return vysledek


def najdi_lekare(config, jmeno):
    for lekar in config["lekari"]:
        if lekar["jmeno"] == jmeno:
            return lekar
    return None


def nazvy_smen(config):
    vysledek = []
    for smena in config["smeny"]:
        vysledek.append(smena["nazev"])
    return vysledek


def potreba_smeny(config, den, nazev_smeny):
    pocet = 0
    for smena in config["smeny"]:
        if smena["nazev"] == nazev_smeny:
            pocet = int(smena["potreba"])
    for vyjimka in config.get("vyjimky_potreby", []):
        if vyjimka["smena"] == nazev_smeny and den in vyjimka["dny"]:
            pocet = int(vyjimka["potreba"])
    return pocet


def prazdny_rozpis(config):
    rozpis = {}
    for den in config["dny"]:
        rozpis[den] = {}
        for smena in nazvy_smen(config):
            rozpis[den][smena] = []
    return rozpis


def kopie_rozpisu(rozpis):
    kopie = {}
    for den in rozpis:
        kopie[den] = {}
        for smena in rozpis[den]:
            kopie[den][smena] = list(rozpis[den][smena])
    return kopie


def seznam_slotu(config):
    sloty = []
    for den in config["dny"]:
        for smena in nazvy_smen(config):
            sloty.append((den, smena))
    return sloty


def pocet_smen_lekare(rozpis, jmeno):
    pocet = 0
    for den in rozpis:
        for smena in rozpis[den]:
            if jmeno in rozpis[den][smena]:
                pocet += 1
    return pocet


def pocet_smen_v_den(rozpis, den, jmeno):
    pocet = 0
    for smena in rozpis[den]:
        if jmeno in rozpis[den][smena]:
            pocet += 1
    return pocet


def lekar_je_nedostupny(lekar, den, smena):
    if den in lekar.get("nedostupne_dny", []):
        return True
    for zakaz in lekar.get("nedostupne", []):
        if zakaz.get("den") != den:
            continue
        if "smena" not in zakaz or zakaz.get("smena") in ("", "*", smena):
            return True
    return False


def muze_jit_na_smenu(config, rozpis, jmeno, den, smena):
    lekar = najdi_lekare(config, jmeno)
    if lekar is None:
        return False
    if lekar_je_nedostupny(lekar, den, smena):
        return False

    jen_smeny = lekar.get("jen_smeny", [])
    if jen_smeny and smena not in jen_smeny:
        return False

    max_na_den = int(config["pravidla"]["max_smen_na_den"])
    if pocet_smen_v_den(rozpis, den, jmeno) >= max_na_den:
        return False

    if lekar.get("max_smen") is not None:
        if pocet_smen_lekare(rozpis, jmeno) >= int(lekar["max_smen"]):
            return False

    # Po nocni smene nesmi lekar dalsi den rano.
    if config["pravidla"].get("po_nocni_ne_dalsi_denni"):
        denni = config["pravidla"].get("denni_smena", "denni")
        nocni = config["pravidla"].get("nocni_smena", "nocni")
        if smena == denni:
            poradi = config["dny"].index(den)
            if poradi > 0:
                vcera = config["dny"][poradi - 1]
                if jmeno in rozpis[vcera].get(nocni, []):
                    return False

    return True


def lekar_muze_v_den(config, lekar, den):
    for smena in nazvy_smen(config):
        if lekar_je_nedostupny(lekar, den, smena):
            continue
        jen_smeny = lekar.get("jen_smeny", [])
        if jen_smeny and smena not in jen_smeny:
            continue
        return True
    return False


def den_jde_obsadit(config, den):
    # Kdyz ma den malo lekaru, nema smysl zkouset vsechny kombinace.
    dostupni = 0
    for lekar in config["lekari"]:
        if lekar_muze_v_den(config, lekar, den):
            dostupni += 1

    potrebne = 0
    for smena in nazvy_smen(config):
        potrebne += potreba_smeny(config, den, smena)

    max_na_den = int(config["pravidla"]["max_smen_na_den"])
    return dostupni * max_na_den >= potrebne


def nemocnice_jde_obsadit(config):
    for den in config["dny"]:
        if not den_jde_obsadit(config, den):
            return False
    return True


def kandidati_pro_slot(config, rozpis, den, smena):
    vysledek = []
    for jmeno in jmena_lekaru(config):
        if muze_jit_na_smenu(config, rozpis, jmeno, den, smena):
            vysledek.append(jmeno)
    return vysledek


def smena_je_kompletni(config, rozpis, den, smena):
    return len(rozpis[den][smena]) == potreba_smeny(config, den, smena)


def zkontroluj_smenu(config, rozpis, den, smena):
    lekari_na_smene = rozpis[den][smena]
    if len(lekari_na_smene) != potreba_smeny(config, den, smena):
        return "Smena " + den + " " + smena + " nema spravny pocet lekaru."
    if len(lekari_na_smene) != len(set(lekari_na_smene)):
        return "Na smene " + den + " " + smena + " je stejny lekar dvakrat."

    for pravidlo in config["pravidla"].get("min_kvalifikace", []):
        if pravidlo["smena"] not in ("*", smena):
            continue
        pocet = 0
        for jmeno in lekari_na_smene:
            lekar = najdi_lekare(config, jmeno)
            if lekar and pravidlo["kvalifikace"] in lekar.get("kvalifikace", []):
                pocet += 1
        if pocet < int(pravidlo["pocet"]):
            return "Na smene " + den + " " + smena + " chybi kvalifikace " + pravidlo["kvalifikace"] + "."

    for dvojice in config["pravidla"].get("nesmi_spolu", []):
        if dvojice[0] in lekari_na_smene and dvojice[1] in lekari_na_smene:
            return dvojice[0] + " a " + dvojice[1] + " nesmi slouzit spolu."

    for pravidlo in config["pravidla"].get("jen_spolu_s", []):
        lekar = pravidlo["lekar"]
        if lekar not in lekari_na_smene:
            continue
        ma_partnera = False
        for partner in pravidlo.get("partneri", []):
            if partner in lekari_na_smene:
                ma_partnera = True
        if not ma_partnera:
            return lekar + " muze slouzit jen s vybranym partnerem."

    return None


def zkontroluj_navaznosti(config, rozpis, den, smena):
    poradi = config["dny"].index(den)
    if poradi == 0:
        return None

    vcera = config["dny"][poradi - 1]
    for pravidlo in config["pravidla"].get("ne_dve_stejne_po_sobe", []):
        if pravidlo.get("smena") != smena:
            continue
        jmeno = pravidlo["lekar"]
        if jmeno in rozpis[den][smena] and jmeno in rozpis[vcera].get(smena, []):
            return jmeno + " nesmi mit smenu " + smena + " dva dny po sobe."

    if config["pravidla"].get("po_nocni_ne_dalsi_denni"):
        denni = config["pravidla"].get("denni_smena", "denni")
        nocni = config["pravidla"].get("nocni_smena", "nocni")
        if smena == denni:
            for jmeno in rozpis[den][denni]:
                if jmeno in rozpis[vcera].get(nocni, []):
                    return jmeno + " mel vcera nocni, dnes nesmi mit denni smenu."
    return None


def zkontroluj_povinne(config, rozpis):
    for pravidlo in config["pravidla"].get("musi_mit_jednu_z", []):
        jmeno = pravidlo["lekar"]
        splneno = False
        for moznost in pravidlo.get("moznosti", []):
            den = moznost["den"]
            smena = moznost["smena"]
            if jmeno in rozpis.get(den, {}).get(smena, []):
                splneno = True
        if not splneno:
            return jmeno + " nema zadnou z povinnych sluzeb."
    return None


def zkontroluj_castecne(config, rozpis, den, smena):
    # Po obsazeni jedne smeny overime jen to, co uz jde poznat.
    duvod = zkontroluj_smenu(config, rozpis, den, smena)
    if duvod:
        return duvod
    return zkontroluj_navaznosti(config, rozpis, den, smena)


def zkontroluj_cely_rozpis(config, rozpis):
    for den in config["dny"]:
        for smena in nazvy_smen(config):
            if den not in rozpis or smena not in rozpis[den]:
                return "V rozpisu chybi smena " + den + " " + smena + "."
            for jmeno in rozpis[den][smena]:
                if najdi_lekare(config, jmeno) is None:
                    return "V rozpisu je neznamy lekar: " + jmeno
                if not muze_jit_na_smenu_pro_kontrolu(config, rozpis, jmeno, den, smena):
                    return jmeno + " nemuze slouzit " + den + " na smene " + smena + "."
            duvod = zkontroluj_smenu(config, rozpis, den, smena)
            if duvod:
                return duvod
            duvod = zkontroluj_navaznosti(config, rozpis, den, smena)
            if duvod:
                return duvod

    for jmeno in jmena_lekaru(config):
        lekar = najdi_lekare(config, jmeno)
        if lekar.get("max_smen") is not None:
            if pocet_smen_lekare(rozpis, jmeno) > int(lekar["max_smen"]):
                return jmeno + " ma vic smen, nez je povoleno."

    return zkontroluj_povinne(config, rozpis)


def muze_jit_na_smenu_pro_kontrolu(config, rozpis, jmeno, den, smena):
    # Pri kontrole hotoveho rozpisu uz je lekar na smene zapsany,
    # proto ho na chvili odebereme a pak pravidla spocitame znovu.
    rozpis[den][smena].remove(jmeno)
    vysledek = muze_jit_na_smenu(config, rozpis, jmeno, den, smena)
    rozpis[den][smena].append(jmeno)
    return vysledek


def text_rozpisu(config, rozpis):
    radky = []
    for den in config["dny"]:
        casti = []
        for smena in nazvy_smen(config):
            lekari = ", ".join(rozpis[den][smena])
            if not lekari:
                lekari = "-"
            casti.append(smena + ": " + lekari)
        radky.append(den + " | " + " | ".join(casti))
    return "\n".join(radky)


def pocet_smen_typu(rozpis, jmeno, smena):
    pocet = 0
    for den in rozpis:
        if jmeno in rozpis[den].get(smena, []):
            pocet += 1
    return pocet


def statistika_rozpisu(config, rozpis):
    # U kazdeho lekare ukazeme, kolik ma kterych smen.
    radky = []
    for jmeno in jmena_lekaru(config):
        casti = []
        for smena in nazvy_smen(config):
            casti.append(smena + " " + str(pocet_smen_typu(rozpis, jmeno, smena)))
        radky.append(jmeno + ": " + ", ".join(casti))
    return "\n".join(radky)
