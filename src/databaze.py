# Ukladani behu, rozpisu a udalosti do SQLite.

import os
import sqlite3
from datetime import datetime


def ted():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def pripoj(cesta):
    slozka = os.path.dirname(cesta)
    if slozka and not os.path.isdir(slozka):
        os.makedirs(slozka)

    spojeni = sqlite3.connect(cesta)
    spojeni.execute("PRAGMA foreign_keys = ON")
    return spojeni


def priprav_databazi(cesta):
    spojeni = pripoj(cesta)
    spojeni.executescript(
        """
        CREATE TABLE IF NOT EXISTS lekari (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            jmeno TEXT NOT NULL UNIQUE,
            kvalifikace TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS smeny (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nazev TEXT NOT NULL UNIQUE,
            potreba INTEGER NOT NULL CHECK (potreba >= 0)
        );

        CREATE TABLE IF NOT EXISTS behy (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            zacatek TEXT NOT NULL,
            konec TEXT,
            nemocnice TEXT NOT NULL,
            rezim TEXT NOT NULL CHECK (rezim IN ('BEZ_OMEZENI', 'LIMIT_N', 'TIMEOUT_X')),
            parametr TEXT,
            stav TEXT NOT NULL CHECK (stav IN ('bezi', 'pauza', 'hotovo', 'ukonceno', 'timeout')),
            nalezeno INTEGER NOT NULL DEFAULT 0 CHECK (nalezeno >= 0)
        );

        CREATE TABLE IF NOT EXISTS rozpisy (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            beh_id INTEGER NOT NULL,
            poradi INTEGER NOT NULL CHECK (poradi > 0),
            obsah TEXT NOT NULL,
            FOREIGN KEY (beh_id) REFERENCES behy(id),
            UNIQUE (beh_id, poradi)
        );

        CREATE TABLE IF NOT EXISTS udalosti (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            beh_id INTEGER NOT NULL,
            cas TEXT NOT NULL,
            proces TEXT NOT NULL,
            zprava TEXT NOT NULL,
            FOREIGN KEY (beh_id) REFERENCES behy(id)
        );
        """
    )
    spojeni.commit()
    spojeni.close()


def uloz_nemocnici(cesta, config):
    spojeni = pripoj(cesta)
    spojeni.execute("DELETE FROM lekari")
    spojeni.execute("DELETE FROM smeny")

    for lekar in config["lekari"]:
        kvalifikace = ", ".join(lekar.get("kvalifikace", []))
        spojeni.execute(
            "INSERT INTO lekari (jmeno, kvalifikace) VALUES (?, ?)",
            (lekar["jmeno"], kvalifikace),
        )

    for smena in config["smeny"]:
        spojeni.execute(
            "INSERT INTO smeny (nazev, potreba) VALUES (?, ?)",
            (smena["nazev"], int(smena["potreba"])),
        )

    spojeni.commit()
    spojeni.close()


def zaloz_beh(cesta, nemocnice, rezim, parametr):
    spojeni = pripoj(cesta)
    kurzor = spojeni.execute(
        """
        INSERT INTO behy (zacatek, nemocnice, rezim, parametr, stav, nalezeno)
        VALUES (?, ?, ?, ?, 'bezi', 0)
        """,
        (ted(), nemocnice, rezim, parametr),
    )
    beh_id = kurzor.lastrowid
    spojeni.commit()
    spojeni.close()
    return beh_id


def zapis_udalost(cesta, beh_id, proces, zprava):
    spojeni = pripoj(cesta)
    spojeni.execute(
        "INSERT INTO udalosti (beh_id, cas, proces, zprava) VALUES (?, ?, ?, ?)",
        (beh_id, ted(), proces, zprava),
    )
    spojeni.commit()
    spojeni.close()


def uloz_rozpisy(cesta, beh_id, rozpisy):
    if not rozpisy:
        return

    spojeni = pripoj(cesta)
    spojeni.executemany(
        "INSERT INTO rozpisy (beh_id, poradi, obsah) VALUES (?, ?, ?)",
        [(beh_id, poradi, obsah) for poradi, obsah in rozpisy],
    )
    nejvyssi = 0
    for poradi, _obsah in rozpisy:
        if poradi > nejvyssi:
            nejvyssi = poradi
    spojeni.execute(
        "UPDATE behy SET nalezeno = ? WHERE id = ?",
        (nejvyssi, beh_id),
    )
    spojeni.commit()
    spojeni.close()


def ukonci_beh(cesta, beh_id, stav, nalezeno):
    spojeni = pripoj(cesta)
    spojeni.execute(
        "UPDATE behy SET konec = ?, stav = ?, nalezeno = ? WHERE id = ?",
        (ted(), stav, nalezeno, beh_id),
    )
    spojeni.commit()
    spojeni.close()


def nastav_stav_behu(cesta, beh_id, stav):
    spojeni = pripoj(cesta)
    spojeni.execute("UPDATE behy SET stav = ? WHERE id = ?", (stav, beh_id))
    spojeni.commit()
    spojeni.close()


def nacti_behy(cesta):
    spojeni = pripoj(cesta)
    radky = spojeni.execute(
        """
        SELECT id, zacatek, konec, nemocnice, rezim, stav, nalezeno
        FROM behy
        ORDER BY id
        """
    ).fetchall()
    spojeni.close()
    return radky


def nacti_udalosti(cesta, beh_id):
    spojeni = pripoj(cesta)
    radky = spojeni.execute(
        """
        SELECT cas, proces, zprava
        FROM udalosti
        WHERE beh_id = ?
        ORDER BY id
        """,
        (beh_id,),
    ).fetchall()
    spojeni.close()
    return radky


def nacti_rozpisy(cesta, beh_id):
    spojeni = pripoj(cesta)
    radky = spojeni.execute(
        """
        SELECT poradi, obsah
        FROM rozpisy
        WHERE beh_id = ?
        ORDER BY poradi
        """,
        (beh_id,),
    ).fetchall()
    spojeni.close()
    return radky
