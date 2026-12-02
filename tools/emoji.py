"""Emoji detection shared by build.py and publish.py.

Site rule: no emoji anywhere. Use inline Font Awesome Free SVG (tools/icons.py) instead.

Flagged:
  * everything in the emoji blocks U+1F000-1FAFF, regional flags, keycaps, ZWJ, VS16 (U+FE0F)
  * BMP characters that are emoji by default (U+2705 U+274C U+2728 U+2B50 ...)
  * BMP "text-default" emoji (U+26A0 U+2714 U+2764 U+2709 ...) - these show up as colour emoji on
    most platforms, so they are flagged too.
Allowed on purpose: ordinary typography such as arrows, geometric shapes, check/cross text marks
(U+2713 U+2717), stars (U+2605 U+2606), (c) (R) and TM. Those arrows/shapes are flagged only when
followed by U+FE0F.
"""
import re

_ALWAYS = (
    '\U0001F000-\U0001FAFF\U0001FB00-\U0001FBFF'
    '\u231A\u231B\u23E9-\u23F3\u23F8-\u23FA\u25FD\u25FE\u2614\u2615\u2648-\u2653\u267F\u2693\u26A1'
    '\u26AA\u26AB\u26BD\u26BE\u26C4\u26C5\u26CE\u26D4\u26EA\u26F2\u26F3\u26F5\u26FA\u26FD'
    '\u2705\u270A\u270B\u2728\u274C\u274E\u2753-\u2755\u2757\u2795-\u2797\u27B0\u27BF\u2B1B\u2B1C\u2B50\u2B55'
    # text-default emoji that render as colour emoji almost everywhere
    '\u2600-\u2604\u260E\u2611\u2618\u261D\u2620\u2622\u2623\u2626\u262A\u262E\u262F\u2638-\u263A'
    '\u2640\u2642\u2660\u2663\u2665\u2666\u2668\u267B\u267E\u2692-\u2697\u2699\u269B\u269C\u26A0'
    '\u26A7\u26B0\u26B1\u26C8\u26CF\u26D1\u26D3\u26E9\u26F0\u26F1\u26F4\u26F7-\u26F9'
    '\u2702\u2708\u2709\u270C\u270D\u270F\u2712\u2714\u2716\u271D\u2721\u2733\u2734\u2744\u2747\u2763\u2764'
    '\u27A1\u2934\u2935\u2B05-\u2B07\u3030\u303D\u3297\u3299'
)
_WITH_VS16 = '\u00A9\u00AE\u2122\u203C\u2049\u2139\u2194-\u2199\u21A9\u21AA\u24C2\u25AA\u25AB\u25B6\u25C0\u25FB\u25FC'

EMOJI_RE = re.compile(
    f'(?:[{_ALWAYS}]|[{_WITH_VS16}]\uFE0F|[#*0-9]\uFE0F?\u20E3)'
    '(?:\uFE0F|\u200D|[\U0001F3FB-\U0001F3FF])*'
    '|[\uFE0F\u200D\u20E3]'
)


def find_emoji(text):
    """[(line_no, char, line_text)] for every emoji occurrence."""
    out = []
    for n, line in enumerate(text.split('\n'), 1):
        for m in EMOJI_RE.finditer(line):
            out.append((n, m.group(0), line.strip()[:80]))
    return out


def strip_emoji(text):
    """Remove emoji and the single space that follows each run (so no double spaces are left)."""
    text = re.sub('(?:' + EMOJI_RE.pattern + ')+[ \t]?', '', text)
    return re.sub(r'[ \t]+$', '', text, flags=re.M)
