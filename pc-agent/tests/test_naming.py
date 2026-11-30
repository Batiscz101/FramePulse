from __future__ import annotations

import unittest

from framepulse_agent.naming import clean_window_title, derive_game_name, pretty_process_name


class PrettyProcessNameTests(unittest.TestCase):
    def test_camel_case_and_digits(self) -> None:
        self.assertEqual(pretty_process_name("Cyberpunk2077.exe"), "Cyberpunk 2077")

    def test_camel_case_without_digits(self) -> None:
        self.assertEqual(pretty_process_name("DOOMEternal.exe"), "DOOM Eternal")
        self.assertEqual(pretty_process_name("EldenRing.exe"), "Elden Ring")

    def test_unreal_suffix(self) -> None:
        self.assertEqual(pretty_process_name("MyGame-Win64-Shipping.exe"), "My Game")

    def test_removes_path_and_extension(self) -> None:
        self.assertEqual(
            pretty_process_name(r"C:\Games\Hades\Hades.exe"),
            "Hades",
        )

    def test_keeps_word_case(self) -> None:
        self.assertEqual(pretty_process_name("HITMAN3.exe"), "HITMAN 3")


class CleanWindowTitleTests(unittest.TestCase):
    def test_removes_launcher_suffix(self) -> None:
        self.assertEqual(clean_window_title("Cyberpunk 2077 - Steam"), "Cyberpunk 2077")
        self.assertEqual(clean_window_title("Hades — Epic Games Launcher"), "Hades")

    def test_removes_technical_brackets(self) -> None:
        self.assertEqual(clean_window_title("My Game (x64)"), "My Game")
        self.assertEqual(clean_window_title("My Game [1.6.1]"), "My Game")

    def test_keeps_meaningful_brackets(self) -> None:
        self.assertEqual(
            clean_window_title("Sea of Thieves (Insider)"),
            "Sea of Thieves (Insider)",
        )

    def test_rejects_non_game_titles(self) -> None:
        self.assertIsNone(clean_window_title("Settings"))
        self.assertIsNone(clean_window_title("Program Manager"))
        self.assertIsNone(clean_window_title("Game.exe"))
        self.assertIsNone(clean_window_title("123456"))
        self.assertIsNone(clean_window_title(""))

    def test_rejects_error_windows(self) -> None:
        self.assertIsNone(clean_window_title("Crash Reporter"))
        self.assertIsNone(clean_window_title("Game - Not Responding"))


class DeriveGameNameTests(unittest.TestCase):
    def test_prefers_window_title(self) -> None:
        self.assertEqual(
            derive_game_name("Cyberpunk2077.exe", "Cyberpunk 2077"),
            "Cyberpunk 2077",
        )

    def test_falls_back_to_process(self) -> None:
        self.assertEqual(derive_game_name("EldenRing.exe", None), "Elden Ring")
        self.assertEqual(derive_game_name("EldenRing.exe", "Settings"), "Elden Ring")

    def test_unknown_process(self) -> None:
        self.assertEqual(derive_game_name("", None), "Unknown game")


class CleanNameTests(unittest.TestCase):
    """[1.1.1] Window titles and process names are cleaned before saving."""

    def test_removes_asterisks(self) -> None:
        # "Minecraft* 1.21.11" -> no asterisk in the database name.
        self.assertEqual(clean_window_title("Minecraft* 1.21.11"), "Minecraft 1.21.11")
        self.assertEqual(derive_game_name("minecraft.exe", "Minecraft*  1.21.11"), "Minecraft 1.21.11")
        self.assertEqual(pretty_process_name("Minecraft*.exe"), "Minecraft")

    def test_collapses_extra_whitespace(self) -> None:
        self.assertEqual(clean_window_title("My   Game\t 1.0"), "My Game 1.0")
        self.assertEqual(pretty_process_name("My  Game.exe"), "My Game")

    def test_removes_marketing_marks(self) -> None:
        self.assertEqual(clean_window_title("Game™"), "Game")
        self.assertEqual(clean_window_title("Game®"), "Game")
        self.assertEqual(clean_window_title("★ Game"), "Game")

    def test_removes_suffixes_and_tags(self) -> None:
        self.assertEqual(pretty_process_name("MyGame-Win64-Shipping.exe"), "My Game")
        self.assertEqual(pretty_process_name("Game-Win64-Shipping.exe"), "Game")
        self.assertEqual(clean_window_title("Game - Steam"), "Game")
        self.assertEqual(clean_window_title("Game [x64]"), "Game")
        self.assertEqual(clean_window_title("Game (DX12)"), "Game")
        self.assertEqual(clean_window_title("Game – Demo"), "Game")
        self.assertEqual(clean_window_title("Game Beta"), "Game")

    def test_trims_edge_separators(self) -> None:
        self.assertEqual(clean_window_title(" - Game - "), "Game")
        self.assertEqual(clean_window_title("_Game_"), "Game")


if __name__ == "__main__":
    unittest.main()
