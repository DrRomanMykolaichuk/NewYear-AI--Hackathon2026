"""Regressions found when using paraphrases in T60."""

import unittest

from agents.intents import parse
from agents.tests.test_dialogue import Conversation


class Wording(unittest.TestCase):
    def test_assignment_is_not_an_order(self):
        for noun in ("Поясни призначення R3.", "Поясни можливість призначення E3 тобі."):
            self.assertEqual(parse(noun).action, "facts")
        for verb in ("Признач", "Призначте", "Призначити"):
            self.assertEqual(parse(verb + " E3 P3").action, "move")

    def test_poll_and_private_recipient(self):
        chat = Conversation()
        chat.send("Беремо за основу A. Чому грант не встигає?")
        chat.send("Погоджую U1")
        question = "Поясніть актуальне навантаження після обміну."
        self.assertEqual(len(chat.send(question).poll), 5)
        one = chat.send(question, "P2")
        self.assertEqual([r["author"] for r in one.replies], ["P2"])
        self.assertIn("E1", one.replies[0]["text"])
        self.assertFalse(one.poll)
        self.assertEqual(parse("Поясніть навантаження після обміну E1").action, "facts")
        self.assertEqual(parse("«" + question + "»").action, "example")
