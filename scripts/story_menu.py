#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""LittleBigPlanet and LittleBigPlanet 2 in LBP3's own Play menu (CUSA00473 1.28), after its Stories button.

LBP3's data still holds both games' story levels and the lists of them. The Play menu is a script, PodStatePlayMenu
(patch_001.farc): DoMenuButtons draws four buttons, and the last, Stories, opens a list made by
SearchDetails.CreateMyDLCLevels. Two copies of that button's code go after it, each with its own label, Gooey node ID
and, when pressed, a Translate(ACTION + n) just before the same call: the runtime (probe.c, stories_install) then
answers that one call with the game's own list of LBP1's or LBP2's story levels.

That list (PodStateSearchList) shows their worlds, each a group of levels. Cross there opened the planet of all worlds,
where LBP3 ignores a world; it now opens the same kind of list with that world's levels.
"""
SCRIPT_PATH = b'gamedata/scripts/podstateplaymenu.ff'
FUNCTION = 'DoMenuButtons__Q5Gooeyi'
LABEL, ACTION = 0x4C425430, 0x4C425530  # 'LBT0' + n, 'LBU0' + n (n: 1 LBP1, 2 LBP2): probe.c's
NODE = 0xf4                             # the Stories button's Gooey node; the copies get the next two
LCi, B, CALL, RETURN = 0x03, 0xa6, 0xa4, 0xa5
LIST_PATH = b'gamedata/scripts/podstatesearchlist.ff'
LIST_FUNCTION = 'UpdateUI__Q5Gooey'
CALLS = (('SearchDetails.CreatePlayer__Q6SlotIDb', 'CreateGroup__Q6SlotIDb'),  # calls it gets: (one of that type, name)
         ('PodComputer.MoveCursorToResult__Q6SlotIDb', 'OnPlanetPushSearchList__Q13SearchDetails'))
# LBP2's introduction was saved with the sequencer at its start played to the end, its last output (the narrator) already
# on; the game tells the narrator's script only when that changes. Rewound: the playhead, that output and the battery
# behind it. Its two scripted notes ("custom script to ...") are hidden in play, but LBP3 draws their text: emptied.
LBP2_INTRODUCTION_PATH = b'gamedata/lbp2/th_da_vinci/final_levels/level_zero/level_zero.bin'
LBP2_INTRODUCTION = [(bytes.fromhex(begin + on + end), bytes.fromhex(begin + off + end)) for begin, on, off, end in (
    ('', '44034000', '00000000', '000002ffffffff0f'),
    ('9102', '3f80000002', '0000000000', 'ffffffff0f019202'),
    ('a502', '3f80000002', '0000000000', 'ffffffff0f01a102'))] + [
    (bytes([2 * len(text)]) + text.encode('utf-16-be'), b'\0') for text in (
        'custom script to play pod_level_zero voice over', 'custom script to unlock costumes in poppet')]
# LBP2's cutscenes play their lines from magic mouths on a sequencer, whose chips LBP3 turns off up to 3.5 s before the line
# ends; LBP2's makers put the next line where this one's sound ends. So SPOKEN, before the mouth's STOP, puts off an "off"
# (not a forced stop) to a subtitled line on a sequencer: AudioTime, 0 in such a mouth, becomes -WAIT. WAITING, before its
# UPDATE, counts that up each frame and stops the mouth (forced) at 0 or once the sound has ended. Lines that LBP3's sound
# list knows (its own stories') stop as before. None: on to the script's own code.
VOICE_PATH, STOP, STOP_LENGTH = b'gamedata/scripts/trigger_speech_bubble.ff', 'TriggerStopMessage__b', 39
STOP_BEGIN = [0x0000000400200007, 0x00000006000400a8, 0xaa3, 0x0000000d000803a4, 0x00000001000c0003, 0x000c00080021003b]
STOP_CALLS = {4: 'Game.IsOnSequencer__Q5Thing', 6: 'Trigger_Speech_Bubble.IsDialogueFileSelected__',
              7: 'Audio.TryGetProgrammerSoundBaseLength__Q6String', 8: 'Audio.GetIsPlaying__Q11AudioHandle',
              13: 'Trigger_Speech_Bubble.GetBehaviour__', 33: 'Trigger_Speech_Bubble.TriggerStopMessage__b'}
WAIT = 150                              # frames (5 s), so that a sequencer stopped for good is not talked over for long
SPOKEN = [
    (0xa8, 4),                                                                     # forced
    *STOP_BEGIN[2:6], (0xa7, 33),                                                  # Behaviour == 1 (while the input is on)
    0x002e000000220195, (0xa7, 34),                                                # IsAnimationActive
    0x000f000000220195, (0xa7, 34),                                                # IsSubtitled
    0xaa3, 0x00000006002201a4, (0xa7, 34),                                         # IsDialogueFileSelected()
    0xaa3, 0x00000004002201a4, (0xa7, 34),                                         # IsOnSequencer(this)
    0x0009000000100b95, 0x100ba3, 0x00000007000803a4, 0x000c0003,                  # TryGetProgrammerSoundBaseLength(Text)
    0x000c00080022003b, (0xa7, 34),                                                # == 0
    (0xffffffff & -WAIT) << 32 | 0xc0003, 0x00390000000c0397, RETURN]              # AudioTime = -WAIT
UPDATE, UPDATE_LENGTH = 'UpdateAudio__', 227
WAITING = [
    0x0039000000300395, 0x180003, 0x0018003000c1003a, (0xa8, 193),                 # AudioTime >= 0
    0x000000300030000b, 0x0039000000300397, 0x0018003000c1003a, (0xa8, 193, 12),   # ++AudioTime >= 0: stop
    0x000a0000005c0b95, 0x5c0ba3, 0x0000000800de01a4, (0xa8, 222),                 # GetIsPlaying(SpeechAudioLoopHandle)
    0x8000000000c60001, 0xaa3, 0x0000000400c601a3, 0x00000021ffff00a4, RETURN]     # stop: TriggerStopMessage(true)
GROUP = 4                               # SlotID's type for a group of levels
START, TRANSLATE, NODE_AT, RETURN_AT, PRESSED, CREATE, END = 195, 204, 210, 277, 280, 295, 304


def high(bits, value):
    return (bits & 0xffffffff) | ((value & 0xffffffff) << 32)


def before(new, code):
    """new, then code; new's branches, (opcode, register) to code or (opcode, register, place in new), filled in."""
    return [high(x[1] << 16 | x[0], (x[2] if len(x) > 2 else len(new)) - i) if isinstance(x, tuple) else x
            for i, x in enumerate(new)] + code


def stop_code(code, call_names):
    """STOP's code after SPOKEN, or None when it is not the one this was made for."""
    if len(code) != STOP_LENGTH or code[:6] != STOP_BEGIN or any(
            call_names[i:i + 1] != [name] for i, name in STOP_CALLS.items()):
        return None
    return before(SPOKEN, code)


def update_code(code, call_names):
    """UPDATE's code after WAITING, or None when it is not the one this was made for."""
    if len(code) != UPDATE_LENGTH or code[43] != WAITING[0] or code[150:153] != WAITING[8:11]:
        return None
    return before(WAITING, code)


def menu_code(code, call_names):
    """DoMenuButtons with the two buttons after Stories, or None when it isn't the 1.28 one. Branches are relative, so
    the button's whole code (its out-of-line part included) is copied as one piece."""
    def calls(at, name):
        return code[at] & 0xff == CALL and call_names[(code[at] >> 32) & 0xffff] == name
    if len(code) != END or code[TRANSLATE] & 0xff != LCi or code[TRANSLATE] >> 32 != 0x22b6668c or \
            code[NODE_AT] & 0xff != LCi or code[NODE_AT] >> 32 != NODE or code[RETURN_AT] != RETURN or \
            code[PRESSED - 4] & 0xff != B or not calls(TRANSLATE + 2, 'LAMS.Translate__i') or \
            not calls(PRESSED + 13, 'Profile.CloseAdventure__') or not calls(CREATE, 'SearchDetails.CreateMyDLCLevels__'):
        return None
    go_on = high(code[PRESSED - 4], END - RETURN_AT)  # in place of a RETURN: on to the next button
    out = code[:RETURN_AT] + [go_on] + code[RETURN_AT + 1:]
    for n in (1, 2):
        c = list(code)
        c[TRANSLATE] = high(c[TRANSLATE], LABEL + n)
        c[NODE_AT] = high(c[NODE_AT], NODE + n)
        # pressed: Translate(ACTION + n) in place of noting which planet the Pod showed, then on to CloseAdventure
        c[PRESSED:PRESSED + 3] = [high(c[TRANSLATE], ACTION + n), c[TRANSLATE + 1], c[TRANSLATE + 2]]
        c[PRESSED + 3] = high(go_on, 10)
        if n == 1:
            c[RETURN_AT] = go_on
        out += c[START:]
    return out


def list_code(code, call_names):
    """The list's UpdateUI, with Cross on a world opening its levels, or None when it isn't the 1.28 one. call_names end
    with CALLS."""
    def calls(at, name):
        return code[at] & 0xff == CALL and call_names[(code[at] >> 32) & 0xffff] == name
    # 295: the pressed result's slot type to r1036; 312: a planet is shown? 313 PodStateSearch : 325 launch the level
    if len(code) != 2044 or code[312] != 0x0000000d07d900a7 or code[295] != 0x001d0408040c03b3 or \
            code[297] != 0x0410040c07f5003b or not calls(294, 'SearchResultHandle.GetSlotID__') or \
            not calls(319, 'PodStateSearch..ctor__Q13SearchDetailsQ12SearchResult') or not calls(368, CALLS[0][0]):
        return None
    at, create, show = len(code), len(call_names) - 2, len(call_names) - 1
    new = [high(code[296], GROUP), code[297],    # r2037 = the type is a group's
           0x0000000307f500a8,                   # yes: open it
           high(code[312], 325 - (at + 3)), high(0xffff00a6, 313 - (at + 4)),
           code[365], 0x0000000004080ba3, code[367], high(code[368], create),  # CreateGroup(slot, false)
           code[257], code[258], code[371], high(0xffff00a4, show),            # PodComputer's list of it
           high(0xffff00a6, 269 - (at + 13))]
    return code[:312] + [high(0xffff00a6, at - 312)] + code[313:] + new
