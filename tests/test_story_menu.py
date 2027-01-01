# SPDX-License-Identifier: GPL-2.0-or-later
"""scripts/story_menu.py: the LBP1 and LBP2 buttons after Stories in the Play menu and their worlds in the level list,
on synthetic code (no game data): each copy's keys and node, that every RETURN but the last goes on to the next button,
where the list's branches go, the calls added to a script, and another script refused."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import quit_menu as qm  # noqa: E402
import story_menu as sm  # noqa: E402

NAMES = ['LAMS.Translate__i', 'Profile.CloseAdventure__', 'SearchDetails.CreateMyDLCLevels__']


def play_menu():
    c = [0x1f] * sm.END
    c[sm.TRANSLATE] = sm.high(0x011c0003, 0x22b6668c)
    c[sm.TRANSLATE + 1], c[sm.TRANSLATE + 2] = 0x011c03a3, sm.high(sm.CALL, 0)
    c[sm.NODE_AT] = sm.high(0x012c0003, sm.NODE)
    c[sm.PRESSED - 4] = sm.high(0xffff0000 | sm.B, 4)
    c[sm.RETURN_AT] = sm.RETURN
    c[sm.PRESSED + 13], c[sm.CREATE] = sm.high(sm.CALL, 1), sm.high(sm.CALL, 2)
    return c


class StoryMenu(unittest.TestCase):
    def test_two_buttons(self):
        original = play_menu()
        new = sm.menu_code(list(original), NAMES)
        size = sm.END - sm.START
        self.assertEqual(len(new), sm.END + 2 * size)
        at = sm.RETURN_AT
        for n in (1, 2):
            at += new[at] >> 32  # the branch in place of the RETURN
            self.assertEqual(at, sm.END + (n - 1) * size)
            part = lambda i: new[at - sm.START + i]
            self.assertEqual(part(sm.TRANSLATE) >> 32, sm.LABEL + n)
            self.assertEqual(part(sm.NODE_AT) >> 32, sm.NODE + n)
            self.assertEqual(part(sm.PRESSED) >> 32, sm.ACTION + n)
            self.assertEqual(sm.PRESSED + 3 + (part(sm.PRESSED + 3) >> 32), sm.PRESSED + 13)
            at += sm.RETURN_AT - sm.START
        self.assertEqual(new[at], sm.RETURN)
        self.assertEqual(new.count(sm.RETURN), 1)
        self.assertEqual(new[:sm.RETURN_AT] + [sm.RETURN] + new[sm.RETURN_AT + 1:sm.END], original)

    def test_another_script_refused(self):
        for at in (sm.TRANSLATE, sm.NODE_AT, sm.RETURN_AT, sm.CREATE, sm.PRESSED + 13):
            c = play_menu()
            c[at] = 0x1f
            self.assertIsNone(sm.menu_code(c, NAMES), at)
        self.assertIsNone(sm.menu_code(play_menu()[:-1], NAMES))

    def test_a_world_opens_its_levels(self):
        names = ['SearchResultHandle.GetSlotID__', 'PodStateSearch..ctor__Q13SearchDetailsQ12SearchResult',
                 sm.CALLS[0][0], 'SearchDetails.' + sm.CALLS[0][1], 'PodComputer.' + sm.CALLS[1][1]]
        c = [0x1f] * 2044
        c[312], c[295], c[297] = 0x0000000d07d900a7, 0x001d0408040c03b3, 0x0410040c07f5003b
        for at, call in ((294, 0), (319, 1), (368, 2)):
            c[at] = sm.high(sm.CALL, call)
        new = sm.list_code(list(c), names)
        self.assertEqual(new[:312] + new[313:2044], c[:312] + c[313:])
        goes = lambda at: (at + (new[at] >> 32)) % 2**32
        self.assertEqual(goes(312), 2044)
        self.assertEqual(new[2044] >> 32, sm.GROUP)
        self.assertEqual([goes(2046), goes(2047), goes(2048), goes(len(new) - 1)], [2049, 325, 313, 269])
        self.assertEqual([(x >> 32) & 0xffff for x in new[2049:] if x & 0xff == sm.CALL], [3, 4])
        c[319] = 0x1f
        self.assertIsNone(sm.list_code(c, names))

    def test_lbp2_introduction_rewound(self):
        saved, wanted = (b'-'.join(c[i] for c in sm.LBP2_INTRODUCTION) for i in (0, 1))
        self.assertEqual(qm.lbp2_introduction_edit(saved), wanted)
        for level in (b'ab', saved * 2):
            self.assertIsInstance(qm.lbp2_introduction_edit(level), str)

    def test_spoken_line_ends_by_itself(self):
        names = [sm.STOP_CALLS.get(i, '') for i in range(34)]
        stop = sm.STOP_BEGIN + [0x1f] * (sm.STOP_LENGTH - 6)
        update = [0x1f] * sm.UPDATE_LENGTH
        update[43], update[150:153] = sm.WAITING[0], sm.WAITING[8:11]
        for change, added, original, goes in ((sm.stop_code, sm.SPOKEN, stop, [25] * 7),
                                              (sm.update_code, sm.WAITING, update, [17, 12, 17])):
            new = change(list(original), names)
            self.assertEqual(new[len(added):], original)
            self.assertEqual(new[len(added) - 1], sm.RETURN)
            self.assertEqual([i + (new[i] >> 32) for i, x in enumerate(added) if isinstance(x, tuple)], goes)
            self.assertIsNone(change(original[:-1], names))
            self.assertIsNone(change([0x1f] * len(original), names))
        self.assertIsNone(sm.stop_code(stop, names[:7] + ['another'] + names[8:]))

    def test_add_call(self):
        body = qm.uleb(0) + b'\0\0' + b'\0\0'                          # no base name, no base script, a flag word
        body += qm.uleb(1) + b'\0\0\0\0' + b'\0\0' + qm.uleb(0)        # one type, named names[0]
        body += qm.uleb(0) + qm.uleb(1) + qm.uleb(0) + qm.uleb(1)         # no field references; one call: type 0, names[1]
        body += qm.uleb(0) * 7                                            # fields to locals: none
        body += qm.uleb(2) + b'\1' + b'\0\2' + qm.uleb(4) + b'T\0f\0' + b'rest'
        self.assertEqual(qm.script_of(body)['call_names'], ['T.f'])
        new = qm.add_call(body, 'T.f', 'another')
        self.assertEqual(qm.script_of(new)['call_names'], ['T.f', 'T.another'])
        self.assertTrue(new.endswith(b'rest'))


if __name__ == '__main__':
    unittest.main()
