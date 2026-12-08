"""Extract the SRW4 benchmark script (stage 38 onward, 200 messages) from the ROMs.

Usage:  python tools/srw4_extract.py

Reads (from the project root):
  Dai-4-ji Super Robot Taisen (Japan).sfc        - original Japanese ROM (3 MB, HiROM, no header)
  Super Robot Wars 4 (English v1.0).sfc          - Aeon Genesis fan translation v1.0 (4 MB)
Writes:
  work/input/srw4-stage38-41.ja.json                     - Japanese source for translation
  work/input/reference/srw4-stage38-41.en-human.json     - human (fan) English, aligned by line

ROM notes (found by reverse engineering, see docs/srw4-rom-notes.md):
  * Script header at JA 0x280000: 3-byte long pointers to message sub-tables (HiROM bank E8 = file 0x28).
    Each sub-table is a list of little-endian 16-bit offsets into its own bank; the list ends where the
    first string begins.  Sub-table 12 = EA:0000 (file 0x2A0000), sub-table 13 = EA:2C4F.
  * The English ROM keeps the slot numbering: sub-table 12 -> table at 0x3456F8 (offsets from 0x340000),
    sub-table 13 -> table at 0x350001 (offsets from 0x350000).
  * JA text: 0x40-0x8F hiragana, 0x90-0xE1 katakana, 0xE2 = 々, 0xE3 = ＝, 0x16-0x2F A-Z, 0x30-0x39 0-9,
    0x11 ー, 0x13 〜, 0x14 ？, 0x15 ！, 0x3A 、, 0x3B … (also used as the ・ separator), 0x3E 「, 0x3F 」, 0xE4 。,
    F0-F5 xx = kanji (index (prefix-0xF0)*256+xx; glyphs at 0x2E0000, index >= 0x400 at 0x224000),
    0x00 = line break after a sentence, F6 = word-wrap, F7 = new box, FE xx yy = portrait,
    FB xx 80 = name variable, FC xx = variable, FF = end.
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JA_ROM = os.path.join(ROOT, 'Dai-4-ji Super Robot Taisen (Japan).sfc')
EN_ROM = os.path.join(ROOT, 'Super Robot Wars 4 (English v1.0).sfc')
KANJI = os.path.join(ROOT, 'tools', 'srw4_kanji_map.json')
OUT_JA = os.path.join(ROOT, 'work', 'input', 'srw4-stage38-41.ja.json')
OUT_EN = os.path.join(ROOT, 'work', 'input', 'reference', 'srw4-stage38-41.en-human.json')
N_LINES = 200

# Name variables. FB 1E = protagonist, FB 30 = rival, FB 18 = protagonist's father (surname),
# FB 12 = protagonist (alternate name form), EN FB 02 = "son"/"daughter" depending on protagonist.
VARS = {0x1E: '{PLAYER}', 0x30: '{RIVAL}', 0x18: '{FATHER}', 0x12: '{PLAYER_NAME}', 0x02: '{SON_OR_DAUGHTER}'}

STAGES = [
    # (stage, ja title, en title, (table, first slot), (table, last slot))
    (38, 'ティターンズ台頭', 'Rise of the Titans', (12, 103), (12, 139)),
    (39, 'エゥーゴとの接触', 'Contact with the AEUG', (12, 140), (12, 205)),
    (40, 'ハイパージェリル', 'Hyper Jeryll', (12, 206), (13, 44)),
    (41, '強襲！阻止限界点', 'Assault! The Point of No Return', (13, 45), (13, 999)),
]


def load():
    ja = open(JA_ROM, 'rb').read()
    en = open(EN_ROM, 'rb').read()
    km = {int(k, 16): v for k, v in json.load(open(KANJI, encoding='utf-8')).items()}
    return ja, en, km


def w16(d, a):
    return d[a] | d[a + 1] << 8


def ja_table():
    t = {}
    hira = [chr(c) for c in range(0x3041, 0x3094) if chr(c) not in 'ゎゐゑ']
    kata = [chr(c) for c in range(0x30A1, 0x30F4) if chr(c) not in 'ヮヰヱ'] + ['ヴ', 'ヵ', '々', '＝']
    for i, ch in enumerate(hira):
        t[0x40 + i] = ch
    for i, ch in enumerate(kata):
        t[0x90 + i] = ch
    for i in range(26):
        t[0x16 + i] = chr(0xFF21 + i)
    for i in range(10):
        t[0x30 + i] = chr(0xFF10 + i)
    t.update({0x11: 'ー', 0x13: '〜', 0x14: '？', 0x15: '！', 0x3A: '、', 0x3B: '…', 0x3E: '「', 0x3F: '」', 0xE4: '。'})
    return t


def en_table():
    t = {0x43: ' ', 0xAA: '.', 0x3A: ',', 0xAE: "'", 0x3C: '(', 0x3D: ')', 0xAB: ': ', 0x15: '!', 0xBD: '?',
         0x60: '-', 0x12: '—', 0x3B: '*', 0x3E: '"', 0x56: ';', 0x00: ' '}
    for i in range(26):
        t[0x16 + i] = chr(65 + i)
        t[0x90 + i] = chr(97 + i)
    for i in range(10):
        t[0xB0 + i] = str(i)
    return t


def decode(d, a, table, kanji=None):
    """Return list of boxes; each box is a string."""
    boxes, cur, i = [], [], a
    while True:
        x = d[i]
        if x == 0xFF:
            break
        if x == 0xFE:
            i += 3
        elif x == 0xFB:
            cur.append(VARS.get(d[i + 1], '{VAR_%02X}' % d[i + 1])); i += 3
        elif x == 0xFC:
            cur.append('{VAR_C%02X}' % d[i + 1]); i += 2
        elif kanji is not None and 0xF0 <= x <= 0xF5:
            k = (x - 0xF0) * 256 + d[i + 1]
            if k not in kanji:
                raise KeyError('unmapped kanji %X at %X' % (k, i))
            cur.append(kanji[k]); i += 2
        elif x == 0xF7:
            boxes.append(''.join(cur)); cur = []; i += 1
        elif x == 0xF6 or (kanji is not None and x == 0x00):
            i += 1  # word-wrap / sentence line break: not meaningful in the Japanese text
        else:
            if x not in table:
                raise KeyError('unmapped byte %02X at %X' % (x, i))
            cur.append(table[x]); i += 1
    boxes.append(''.join(cur))
    return [b for b in boxes if b.strip()]


def fix_ja(s):
    # a lone … between katakana is the name separator ・ (ウィル…ウィプス -> ウィル・ウィプス)
    return re.sub(r'(?<=[ァ-ヴー])…(?=[ァ-ヴ])', '・', s)


def fix_en(s):
    return re.sub(r' {2,}', ' ', s).strip()


def split_speaker_ja(box):
    m = re.match(r'^([^「」]{1,20})「(.*)」$', box, re.S)
    return (m.group(1), m.group(2)) if m else (None, box)


def split_speaker_en(box):
    m = re.match(r'^([^:]{1,25}): (.*)$', box, re.S)
    return (m.group(1), m.group(2)) if m else (None, box)


def subtable(d, addr):
    bank = addr & 0xFF0000
    offs, i, first = [], addr, None
    while True:
        o = w16(d, i)
        first = o if first is None else min(first, o)
        if i >= bank + first:
            return offs
        offs.append(bank + o)
        i += 2


def stage_of(tab, slot):
    for st, jt, et, lo, hi in STAGES:
        if lo <= (tab, slot) <= hi:
            return st
    raise ValueError((tab, slot))


def main():
    ja, en, km = load()
    jt, et = ja_table(), en_table()
    tables = {
        12: ([0x2A0000 + w16(ja, 0x2A0000 + 2 * i) for i in range(246)],
             lambda s: 0x340000 + w16(en, 0x3456F8 + 2 * s)),
        13: (subtable(ja, 0x2A2C4F), lambda s: 0x350000 + w16(en, 0x350001 + 2 * s)),
    }
    rows, refs, seen = [], [], set()
    for tab, first in ((12, 103), (13, 0)):
        lst, en_addr = tables[tab]
        for slot in range(first, len(lst)):
            if len(rows) == N_LINES:
                break
            a = lst[slot]
            if a in seen:      # two slots sharing one string: keep the first
                continue
            seen.add(a)
            jboxes = [fix_ja(b) for b in decode(ja, a, jt, km)]
            eboxes = [fix_en(b) for b in decode(en, en_addr(slot), et)]
            n = len(rows) + 1
            spk = split_speaker_ja(jboxes[0])[0]
            row = {
                'line': n,
                'stage': stage_of(tab, slot),
                'table': tab,
                'slot': slot,
                'speaker': spk,
                'source': '\n'.join(jboxes),
            }
            if spk in ('{PLAYER}', '{RIVAL}'):
                row['protagonist_variant'] = True
            rows.append(row)
            refs.append({
                'line': n,
                'table': tab,
                'slot': slot,
                'speaker': split_speaker_en(eboxes[0])[0],
                'reference': '\n'.join(eboxes),
            })
    sections = []
    for st, jtitle, etitle, lo, hi in STAGES:
        ls = [r['line'] for r in rows if r['stage'] == st]
        if ls:
            sections.append({'stage': st, 'title_ja': jtitle, 'title_en_fan': etitle,
                             'first_line': ls[0], 'last_line': ls[-1], 'lines': len(ls)})
    notes = [
        'One row = one in-game message (a string from the message table). A message can span several text boxes; each box is on its own line in "source", always written as Speaker「text」.',
        'Keep the Speaker「...」 shape in the translation: translate the speaker name, then the line, one output line per source line.',
        'Placeholders are filled in by the game and must be kept unchanged: {PLAYER} = protagonist\'s name (chosen by the player; male or female, with one of several personality types), {RIVAL} = the rival\'s name (a former friend now with the Titans; the rival\'s sex and personality depend on the protagonist), {FATHER} = protagonist\'s father (used as "{FATHER}博士" = Dr. {FATHER}), {PLAYER_NAME} = protagonist name variant.',
        'Rows marked protagonist_variant are spoken by {PLAYER} or {RIVAL}. A run of such rows usually holds alternative versions of the same moment; the game shows only the one that matches the chosen protagonist. Each variant has its own voice (polite, casual, cutesy, stern...): keep them distinct.',
        'The message table is not strictly in play order: a few battle lines and conditional lines sit between scenes.',
        '… in runs (………) is the game\'s ellipsis; ＝ joins first and last names (ブライト＝ノア). 我々 and the like use 々.',
        'A human English translation of the same lines exists for scoring. Translators must not read work/input/reference/.',
    ]
    ja_doc = {
        'game': 'Dai-4-ji Super Robot Taisen (Super Robot Wars 4, SNES, 1995)',
        'source_language': 'ja',
        'source_rom': os.path.basename(JA_ROM),
        'coverage': 'Stage 38 onward, %d messages (stages 38-41)' % len(rows),
        'notes': notes,
        'sections': sections,
        'rows': rows,
    }
    en_doc = {
        'game': 'Super Robot Wars 4',
        'language': 'en',
        'kind': 'human reference translation (do not show to translators)',
        'source_rom': os.path.basename(EN_ROM),
        'translator': 'Aeon Genesis fan translation, v1.0',
        'notes': [
            'Aligned to work/input/srw4-stage38-41.ja.json by line number (same message slot).',
            'The fan translation is a localisation: it sometimes rewords, merges or splits sentences, and its box breaks do not always match the Japanese.',
            'Placeholders: {PLAYER}, {RIVAL}, {FATHER}, {SON_OR_DAUGHTER} (the game prints "son" or "daughter").',
        ],
        'rows': refs,
    }
    os.makedirs(os.path.dirname(OUT_EN), exist_ok=True)
    for path, doc in ((OUT_JA, ja_doc), (OUT_EN, en_doc)):
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write('\n')
        print('wrote', os.path.relpath(path, ROOT), len(doc['rows']), 'rows')


if __name__ == '__main__':
    main()
