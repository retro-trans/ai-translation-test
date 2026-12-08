# SRW4 ROM notes (test 3 source)

How `tools/srw4_extract.py` gets the text for `work/input/srw4-stage38-41.ja.json` and the human reference `work/input/reference/srw4-stage38-41.en-human.json`.

## ROMs (project root)

| File | Notes |
|---|---|
| `Dai-4-ji Super Robot Taisen (Japan).sfc` | Original, 3 MB, HiROM, no copier header |
| `Super Robot Wars 4 (English v1.0).sfc` | Aeon Genesis fan translation v1.0, expanded to 4 MB |

## Japanese script

- **Header** at `0x280000`: a list of 3-byte pointers to the message sub-tables. HiROM bank `E8` is file `0x280000`.
  - Entry 12 is `EA:0000`, i.e. file `0x2A0000`.
  - Entry 13 is `EA:2C4F`.
- **Sub-tables.** Each one is a list of little-endian 16-bit offsets into its own bank. The list ends where the first string begins.
  - Two slots can point at the same string.
  - Slots are not always in address order: conditional lines were added later.
- **Benchmark range:**
  - Sub-table 12, slots 103-245.
    - Stage 38 *ティターンズ台頭*: 103-139.
    - Stage 39 *エゥーゴとの接触*: 140-205.
    - Stage 40 *ハイパージェリル* starts at 206.
  - Sub-table 13, slots 0-57.
    - Stage 40 continues: 0-44.
    - Stage 41 *強襲！阻止限界点*: from 45.
  - Slot 13:34 shares its string with 13:33 and is skipped.

### Text encoding

| Bytes | Meaning |
|---|---|
| `40`-`8F` | Hiragana, ぁ-ゔ without ゎゐゑ |
| `90`-`E1` | Katakana, ァ-ヶ without ヮヰヱ |
| `E2` | 々 |
| `E3` | ＝ |
| `16`-`2F` | Ａ-Ｚ |
| `30`-`39` | ０-９ |
| `11` | ー |
| `13` | 〜 |
| `14` | ？ |
| `15` | ！ |
| `3A` | 、 |
| `3B` | … (a single one between katakana is the ・ name separator) |
| `3E` | 「 |
| `3F` | 」 |
| `E4` | 。 |
| `F0`-`F5 xx` | Kanji, index = (prefix − 0xF0) × 256 + xx |
| `00` | Line break after a sentence |
| `F6` | Word wrap |
| `F7` | New text box |
| `FE xx yy` | Portrait |
| `FB xx 80` | Name variable (see below) |
| `FC xx` | Variable |
| `FF` | End of string |

Name variables (`FB xx 80`):

| `xx` | Placeholder | Meaning |
|---|---|---|
| `1E` | `{PLAYER}` | Protagonist |
| `30` | `{RIVAL}` | Rival |
| `18` | `{FATHER}` | Protagonist's father |
| `12` | `{PLAYER_NAME}` | Another protagonist name form |

Kanji font:

- 16×16, 1 bpp, 32 bytes per glyph.
- Each glyph is stored as its left 8-pixel column (16 bytes), then its right column.
- Index < 0x400: glyph at `0x2E0000 + index*32`.
- Index ≥ 0x400: glyph at `0x224000 + (index-0x400)*32`.
- The game has no text encoding table for kanji, so each glyph was rendered and read by eye. The results are in `tools/srw4_kanji_map.json`, which covers only the 378 kanji the benchmark needs.
- Character full names come from the name list at about `0x126400`.

## English script (fan translation)

- The patch keeps the Japanese slot numbers, so the two scripts line up slot for slot:
  - Sub-table 12: offset table at `0x3456F8`, offsets counted from `0x340000`.
  - Sub-table 13: offset table at `0x350001`, offsets counted from `0x350000`.
- Encoding:
  - Letters: `16`-`2F` A-Z, `90`-`A9` a-z.
  - Digits: `B0`-`B9`.
  - Spacing: `43` space, `AB` ": ".
  - Punctuation: `AA` `.`, `3A` `,`, `AE` `'`, `15` `!`, `BD` `?`, `60` `-`, `12` `—`, `3B` `*` (emphasis), `3E` `"`, `56` `;`.
  - Variables: `FB 02 80` prints "son" or "daughter".
- The translation is a localisation. Its box splits sometimes differ from the Japanese, and some lines are reworded freely.
