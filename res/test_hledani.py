# Jednoduche testy pravidel a hledani.

import os
import sys
import unittest

KOREN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KOREN, "src"))

import konfigurace
import pravidla
import hledani


class TestHledani(unittest.TestCase):
    def test_vo1_najde_vsechny_rozpisy(self):
        config = konfigurace.nacti_nemocnici(os.path.join(KOREN, "config", "vo1.json"))
        rozpisy = hledani.spocitej_vsechny(config)
        # Kazdy den jsou 2 moznosti: kdo ma denni a kdo nocni.
        self.assertEqual(len(rozpisy), 128)
        for rozpis in rozpisy:
            self.assertIsNone(pravidla.zkontroluj_cely_rozpis(config, rozpis))

    def test_r5x_nema_reseni(self):
        config = konfigurace.nacti_nemocnici(os.path.join(KOREN, "config", "r5x.json"))
        rozpisy = hledani.spocitej_vsechny(config, limit=1)
        self.assertEqual(len(rozpisy), 0)

    def test_spatny_rozpis_se_pozna(self):
        config = konfigurace.nacti_nemocnici(os.path.join(KOREN, "config", "vo1.json"))
        rozpis = pravidla.prazdny_rozpis(config)
        for den in config["dny"]:
            rozpis[den]["denni"] = ["Adam"]
            rozpis[den]["nocni"] = ["Adam"]
        duvod = pravidla.zkontroluj_cely_rozpis(config, rozpis)
        self.assertIsNotNone(duvod)

    def test_statistika_pocita_denni_a_nocni(self):
        config = konfigurace.nacti_nemocnici(os.path.join(KOREN, "config", "vo1.json"))
        rozpis = pravidla.prazdny_rozpis(config)
        for den in config["dny"]:
            rozpis[den]["denni"] = ["Adam"]
            rozpis[den]["nocni"] = ["Barbora"]
        text = pravidla.statistika_rozpisu(config, rozpis)
        self.assertIn("Adam: denni 7, nocni 0", text)
        self.assertIn("Barbora: denni 0, nocni 7", text)

    def test_vo2_najde_aspon_jeden_nebo_zahlasi_ze_neni(self):
        config = konfigurace.nacti_nemocnici(os.path.join(KOREN, "config", "vo2.json"))
        rozpisy = hledani.spocitej_vsechny(config, limit=5)
        for rozpis in rozpisy:
            self.assertIsNone(pravidla.zkontroluj_cely_rozpis(config, rozpis))
            self.assertTrue(
                "David" in rozpis["pondeli"]["denni"] or "David" in rozpis["utery"]["nocni"]
            )


if __name__ == "__main__":
    unittest.main()
