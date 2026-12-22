"""Turning a prompt into countable, non-sensitive pieces: words and short phrases. Never the prompt itself."""
import re

LONG = 4000          # longer prompts are mostly pastes: counted as prompts, left out of the vocabulary
PHRASE_MAX = 40      # only prompts this short are kept as a phrase
_BLOCK = re.compile(r"<([a-zA-Z][\w-]*)\b[^>]*>.*?</\1[^>]*>", re.S)
_CODE = re.compile(r"```.*?(```|$)|`[^`\n]*`", re.S)
_NOISE = re.compile(r"https?://\S+|\S+@\S+|\S*[\\/_=]\S*|\S*\d\S*")
_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*")
_PHRASE = re.compile(r"[^\W\d_][^\W\d_' ,.!?]*(?:[ ,.!?']+[^\W\d_]+)*[ .!?]*")


def clean(text):
    """Drop tags, code, links, paths, emails and anything with digits (keys, ids, phone numbers)."""
    text = _BLOCK.sub(" ", text.replace("\u2019", "'"))
    return _NOISE.sub(" ", _CODE.sub(" ", text))


def plain(text):
    """Without tags, code and links, but with punctuation and digits. Only for counting, never for keeping."""
    return re.sub(r"https?://\S+", " ", _CODE.sub(" ", _BLOCK.sub(" ", text))).strip()


def words(text, banned=()):
    out = []
    for w in _WORD.findall(clean(text).lower()):
        if 2 <= len(w) <= 20 and not any(b in w for b in banned):
            out.append(w)
    return out


def phrase(text, banned=()):
    """A short prompt in normal form ("Yes, push!" -> "yes, push"), or None if it could hold anything private."""
    t = re.sub(r"\s+", " ", text.replace("\u2019", "'")).strip().lower()
    if not t or len(t) > PHRASE_MAX or not _PHRASE.fullmatch(t) or any(b in t for b in banned):
        return None
    return t.rstrip(" .!?,") or None
