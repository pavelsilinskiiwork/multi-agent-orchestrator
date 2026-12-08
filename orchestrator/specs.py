"""Two task specs. Each has the text the agents see, and, kept apart, acceptance tests and reference code the agents never see."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Spec:
    id: str
    text: str
    solution: dict[str, str]  # function name -> correct code
    buggy: dict[str, str]  # function name -> plausible wrong code
    acceptance: str  # pytest file; imports from `module`


TEXTUTIL = Spec(
    id="textutil",
    text=(
        "Write a module with two functions.\n"
        "word_count(text): the number of words, where words are separated by any amount of whitespace. The empty string has 0 words.\n"
        "title_case(text): capitalise the first letter of every word and lower-case the rest, joining words with single spaces; "
        '"it\'s" becomes "It\'s".'
    ),
    solution={
        "word_count": "def word_count(text):\n    return len(text.split())\n",
        "title_case": "def title_case(text):\n    return ' '.join(w.capitalize() for w in text.split())\n",
    },
    buggy={
        "word_count": "def word_count(text):\n    return len(text.split(' '))\n",
        "title_case": "def title_case(text):\n    return text.title()\n",
    },
    acceptance=(
        "from module import title_case, word_count\n\n\n"
        "def test_word_count():\n    assert word_count('a b  c') == 3 and word_count('') == 0 and word_count('  x ') == 1\n\n\n"
        "def test_title_case():\n    assert title_case(\"it's  a DOG\") == \"It's A Dog\" and title_case('') == ''\n"
    ),
)

NUMUTIL = Spec(
    id="numutil",
    text=(
        "Write a module with two functions.\n"
        "clamp(x, lo, hi): x limited to the range lo..hi; raise ValueError if lo is greater than hi.\n"
        "chunk(items, n): the list split into lists of n items, the last one possibly shorter; raise ValueError if n is below 1."
    ),
    solution={
        "clamp": (
            "def clamp(x, lo, hi):\n    if lo > hi:\n        raise ValueError('lo must not exceed hi')\n    return max(lo, min(x, hi))\n"
        ),
        "chunk": (
            "def chunk(items, n):\n    if n < 1:\n        raise ValueError('n must be at least 1')\n"
            "    return [items[i : i + n] for i in range(0, len(items), n)]\n"
        ),
    },
    buggy={
        "clamp": "def clamp(x, lo, hi):\n    return min(x, hi)\n",
        "chunk": "def chunk(items, n):\n    return [items[i : i + n] for i in range(0, len(items) - n + 1, n)]\n",
    },
    acceptance=(
        "import pytest\n\nfrom module import chunk, clamp\n\n\n"
        "def test_clamp():\n    assert clamp(5, 1, 3) == 3 and clamp(-1, 0, 3) == 0 and clamp(2, 0, 3) == 2\n"
        "    with pytest.raises(ValueError):\n        clamp(1, 3, 1)\n\n\n"
        "def test_chunk():\n    assert chunk([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]] and chunk([], 3) == []\n"
        "    with pytest.raises(ValueError):\n        chunk([1], 0)\n"
    ),
)

SPECS = {s.id: s for s in (TEXTUTIL, NUMUTIL)}
