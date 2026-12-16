"""Offline coding templates matched to the request (v14.3).

Used only when server AI is unavailable. Earlier versions returned
the same is_prime() template for every Python request (e.g. "write
a python function to reverse a string" got a prime checker). Now the
request is matched against small, correct, runnable snippets by task;
when nothing matches, None is returned and the caller answers
honestly instead of showing unrelated code.
"""

from __future__ import annotations

import re

NL = chr(10)
FENCE = chr(96) * 3


def _block(lang: str, lines: list[str], note: str) -> str:
    return FENCE + lang + NL + NL.join(lines) + NL + FENCE + NL + note


# (keywords (all lowercase, any matches), python lines, js lines, note)
_TASKS: list[tuple[tuple[str, ...], list[str], list[str], str]] = [
    (("reverse a string", "reverse string", "string reverse",
      "reverse the string", "reverse a word", "reverse text"),
     ["def reverse_string(text: str) -> str:",
      "    return text[::-1]",
      "",
      "print(reverse_string(\"Hyderabad\"))  # dabaredyH"],
     ["function reverseString(text) {",
      "  return [...text].reverse().join(\"\");",
      "}",
      "",
      "console.log(reverseString(\"Hyderabad\")); // dabaredyH"],
     "Slicing with a step of -1 walks the string backwards: O(n) time."),
    (("palindrome",),
     ["def is_palindrome(text: str) -> bool:",
      "    cleaned = \"\".join(ch.lower() for ch in text if ch.isalnum())",
      "    return cleaned == cleaned[::-1]",
      "",
      "print(is_palindrome(\"Malayalam\"))  # True"],
     ["function isPalindrome(text) {",
      "  const c = text.toLowerCase().replace(/[^a-z0-9]/g, \"\");",
      "  return c === [...c].reverse().join(\"\");",
      "}",
      "",
      "console.log(isPalindrome(\"Malayalam\")); // true"],
     "Normalise case and drop non-alphanumerics, then compare with the reverse."),
    (("fibonacci",),
     ["def fibonacci(n: int) -> list[int]:",
      "    seq, a, b = [], 0, 1",
      "    for _ in range(n):",
      "        seq.append(a)",
      "        a, b = b, a + b",
      "    return seq",
      "",
      "print(fibonacci(10))  # [0, 1, 1, 2, 3, 5, 8, 13, 21, 34]"],
     ["function fibonacci(n) {",
      "  const seq = []; let a = 0, b = 1;",
      "  for (let i = 0; i < n; i++) { seq.push(a); [a, b] = [b, a + b]; }",
      "  return seq;",
      "}",
      "",
      "console.log(fibonacci(10));"],
     "Iterative version: O(n) time, no recursion limit."),
    (("factorial",),
     ["def factorial(n: int) -> int:",
      "    if n < 0:",
      "        raise ValueError(\"n must be >= 0\")",
      "    result = 1",
      "    for i in range(2, n + 1):",
      "        result *= i",
      "    return result",
      "",
      "print(factorial(5))  # 120"],
     ["function factorial(n) {",
      "  if (n < 0) throw new Error(\"n must be >= 0\");",
      "  let r = 1;",
      "  for (let i = 2; i <= n; i++) r *= i;",
      "  return r;",
      "}",
      "",
      "console.log(factorial(5)); // 120"],
     "Loop multiplication: O(n) time, O(1) space."),
    (("prime",),
     ["def is_prime(n: int) -> bool:",
      "    if n < 2:",
      "        return False",
      "    i = 2",
      "    while i * i <= n:",
      "        if n % i == 0:",
      "            return False",
      "        i += 1",
      "    return True",
      "",
      "print([n for n in range(20) if is_prime(n)])"],
     ["function isPrime(n) {",
      "  if (n < 2) return false;",
      "  for (let i = 2; i * i <= n; i++) if (n % i === 0) return false;",
      "  return true;",
      "}",
      "",
      "console.log(isPrime(17)); // true"],
     "Trial division up to sqrt(n): O(sqrt(n)) time, O(1) space."),
    (("fizzbuzz", "fizz buzz"),
     ["for i in range(1, 16):",
      "    out = (\"Fizz\" if i % 3 == 0 else \"\") + (\"Buzz\" if i % 5 == 0 else \"\")",
      "    print(out or i)"],
     ["for (let i = 1; i <= 15; i++) {",
      "  const out = (i % 3 === 0 ? \"Fizz\" : \"\") + (i % 5 === 0 ? \"Buzz\" : \"\");",
      "  console.log(out || i);",
      "}"],
     "Build the word from both divisibility checks; print the number if empty."),
    (("binary search",),
     ["def binary_search(items: list[int], target: int) -> int:",
      "    lo, hi = 0, len(items) - 1",
      "    while lo <= hi:",
      "        mid = (lo + hi) // 2",
      "        if items[mid] == target:",
      "            return mid",
      "        if items[mid] < target:",
      "            lo = mid + 1",
      "        else:",
      "            hi = mid - 1",
      "    return -1",
      "",
      "print(binary_search([1, 3, 5, 7, 9], 7))  # 3"],
     ["function binarySearch(items, target) {",
      "  let lo = 0, hi = items.length - 1;",
      "  while (lo <= hi) {",
      "    const mid = (lo + hi) >> 1;",
      "    if (items[mid] === target) return mid;",
      "    if (items[mid] < target) lo = mid + 1; else hi = mid - 1;",
      "  }",
      "  return -1;",
      "}"],
     "Halve the sorted search range each step: O(log n)."),
    (("sort", "bubble sort"),
     ["def bubble_sort(items: list[int]) -> list[int]:",
      "    items = list(items)",
      "    for end in range(len(items) - 1, 0, -1):",
      "        for i in range(end):",
      "            if items[i] > items[i + 1]:",
      "                items[i], items[i + 1] = items[i + 1], items[i]",
      "    return items",
      "",
      "print(bubble_sort([5, 2, 9, 1]))  # [1, 2, 5, 9]",
      "# In real code just use sorted(items)."],
     ["const sorted = [5, 2, 9, 1].slice().sort((a, b) => a - b);",
      "console.log(sorted); // [1, 2, 5, 9]"],
     "Bubble sort is O(n^2) and only for learning; built-in sort is O(n log n)."),
    (("count words", "word count", "count the words", "word frequency"),
     ["from collections import Counter",
      "",
      "def word_counts(text: str) -> Counter:",
      "    return Counter(text.lower().split())",
      "",
      "print(word_counts(\"the cat and the hat\").most_common(2))"],
     ["function wordCounts(text) {",
      "  const counts = {};",
      "  for (const w of text.toLowerCase().split(/\\s+/).filter(Boolean)) counts[w] = (counts[w] || 0) + 1;",
      "  return counts;",
      "}"],
     "Split on whitespace and tally with a dictionary / Counter."),
    (("read a file", "read file", "read a csv", "read csv", "open a file"),
     ["import csv",
      "",
      "with open(\"data.csv\", newline=\"\", encoding=\"utf-8\") as f:",
      "    for row in csv.DictReader(f):",
      "        print(row)"],
     ["const fs = require(\"fs\");",
      "const text = fs.readFileSync(\"data.csv\", \"utf8\");",
      "console.log(text.split(\"\\n\").length, \"lines\");"],
     "Use a context manager so the file is always closed."),
    (("largest", "maximum", "max of", "find max", "biggest number"),
     ["def largest(numbers: list[float]) -> float:",
      "    if not numbers:",
      "        raise ValueError(\"empty list\")",
      "    best = numbers[0]",
      "    for n in numbers[1:]:",
      "        if n > best:",
      "            best = n",
      "    return best",
      "",
      "print(largest([3, 9, 4]))  # 9  (or simply max(...))"],
     ["console.log(Math.max(...[3, 9, 4])); // 9"],
     "One pass keeping the best value so far: O(n)."),
    (("sum of", "sum a list", "sum the list", "add numbers", "average", "mean of"),
     ["numbers = [4, 8, 15, 16, 23, 42]",
      "total = sum(numbers)",
      "print(total, total / len(numbers))  # sum and average"],
     ["const numbers = [4, 8, 15, 16, 23, 42];",
      "const total = numbers.reduce((a, b) => a + b, 0);",
      "console.log(total, total / numbers.length);"],
     "sum()/reduce add the items; divide by the length for the mean."),
    (("hello world", "hello, world"),
     ["print(\"Hello, World!\")"],
     ["console.log(\"Hello, World!\");"],
     "The classic first program."),
]

_SQL = _block("sql", [
    "SELECT department, COUNT(*) AS employees",
    "FROM employees",
    "WHERE active = 1",
    "GROUP BY department",
    "ORDER BY employees DESC;",
], "SELECT picks columns, WHERE filters rows, GROUP BY aggregates per group, ORDER BY sorts the result.")


def _wants_js(lowered: str) -> bool:
    return bool(re.search(r"\b(javascript|js|node|nodejs|react|typescript|ts)\b", lowered))


def match_template(question: str) -> str | None:
    """A runnable snippet that matches the request, or None."""
    lowered = " ".join(question.lower().split())
    js = _wants_js(lowered)
    for keywords, py_lines, js_lines, note in _TASKS:
        if any(k in lowered for k in keywords):
            if js:
                return _block("javascript", js_lines, note)
            return _block("python", py_lines, note)
    if re.search(r"\bsql\b|\bselect\b.*\bfrom\b|group by|join", lowered):
        return _SQL
    return None
