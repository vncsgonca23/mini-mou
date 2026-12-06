from pathlib import Path
import re
import shutil
import subprocess
import tempfile


ERROR = b"Error\n"
DICT_ERROR = b"Dict Error\n"
WORDS = (
    "zero one two three four five six seven eight nine ten eleven twelve "
    "thirteen fourteen fifteen sixteen seventeen eighteen nineteen"
).split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
SCALES = (
    "thousand million billion trillion quadrillion quintillion sextillion "
    "septillion octillion nonillion decillion undecillion"
).split()
REFERENCE = {
    **dict(enumerate(WORDS)),
    **{20 + index * 10: word for index, word in enumerate(TENS)},
    100: "hundred",
    **{1000 ** index: word for index, word in enumerate(SCALES, 1)},
}


def run(binary, args, stdin=b""):
    with tempfile.TemporaryFile() as output:
        try:
            result = subprocess.run(
                [binary, *args], input=stdin, stdout=output,
                stderr=subprocess.DEVNULL, timeout=5,
            )
        except subprocess.TimeoutExpired:
            return None, "timed out after 5 seconds"
        if result.returncode < 0:
            return None, f"terminated by signal {-result.returncode}"
        output.seek(0)
        data = output.read(4097)
        if len(data) > 4096:
            return None, "more than 4096 bytes on stdout"
        return data, None


def report(label, problem):
    print(f"    FAIL {label} ({problem})" if problem else f"    OK   {label}")


def check(binary, label, args, expected):
    data, problem = run(binary, args)
    if problem is None and data != expected:
        problem = f"expected {expected!r}, got {data[:120]!r}"
    report(label, problem)
    return problem is None


def write_dictionary(path, entries, spaced=False):
    if spaced:
        content = "".join(f"\n{key}   :    {word}   \n" for key, word in entries.items())
    else:
        content = "".join(f"{key}: {word}\n" for key, word in entries.items())
    Path(path).write_text(content, encoding="ascii")


def mandatory():
    numbers = [
        ("0", "zero"), ("0000", "zero"), ("00042", "forty two"),
        ("42", "forty two"), ("19", "nineteen"),
        ("20", "twenty"), ("100", "one hundred"), ("105", "one hundred five"),
        ("100000", "one hundred thousand"), ("1000001", "one million one"),
        ("1001000", "one million one thousand"),
        ("4294967296", "four billion two hundred ninety four million "
                     "nine hundred sixty seven thousand two hundred ninety six"),
        ("1" + "0" * 21, "one sextillion"),
        ("1000000000000000000000042", "one septillion forty two"),
        ("1" + "0" * 36, "one undecillion"),
    ]
    cases = [(f"default dictionary: {n}", [n], f"{words}\n".encode())
             for n, words in numbers]
    cases.extend((f"invalid number: {value!r}", [value], ERROR)
                 for value in ("", "-1", "10.4", "42x", "4 2"))
    cases.extend([
        ("missing arguments", [], ERROR),
        ("too many arguments", ["alternate.dict", "42", "0"], ERROR),
        ("alternate dictionary with reordered keys and padded values",
         ["alternate.dict", "20"], b"hey everybody !\n"),
        ("alternate dictionary words are used in a compound number",
         ["alternate.dict", "21"], b"hey everybody ! first-box\n"),
        ("printable punctuation and internal spaces are preserved",
         ["alternate.dict", "3"], b"third:  box!\n"),
        ("dictionary with additional entries still converts standard values",
         ["alternate.dict", "42"], b"forty two\n"),
        ("malformed dictionary", ["malformed.dict", "42"], DICT_ERROR),
        ("missing dictionary file", ["missing-rush02.dict", "42"], DICT_ERROR),
        ("dictionary cannot represent the requested number",
         ["numbers.dict", "1" + "0" * 42], DICT_ERROR),
    ])
    print("  Mandatory conversion and input validation")
    return all([check("./rush-02", *case) for case in cases])


def bonus():
    print("  Optional features")
    binaries = ["./rush-02"]
    try:
        result = subprocess.run(
            ["make", "bonus"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=15,
        )
        if result.returncode == 0 and Path("rush-02-bonus").is_file():
            binaries.insert(0, "./rush-02-bonus")
    except subprocess.TimeoutExpired:
        print("    --   make bonus timed out")

    punctuation = stdin = translation = False
    for binary in binaries:
        for number, canonical in (
            ("42", b"forty two\n"),
            ("105", b"one hundred five\n"),
            ("1000042", b"one million forty two\n"),
        ):
            data, problem = run(binary, [number])
            if problem is None and data != canonical and data.endswith(b"\n"):
                normalized = re.sub(rb"[-,]", b" ", data)
                normalized = re.sub(rb"\band\b", b" ", normalized)
                punctuation |= normalized.split() == canonical.split()
        data, _ = run(binary, ["-"], b"42\n0\n100000\n")
        stdin |= data in (b"forty two\nzero\none hundred thousand\n",
                           b"forty-two\nzero\none hundred thousand\n")
        data, _ = run(binary, ["translated.dict", "42"])
        translation |= data in (b"quarenta dois\n", b"quarenta e dois\n",
                                b"quarenta-dois\n")
    for label, passed in (
        ("punctuation or conjunctions", punctuation),
        ("conversion with a translated dictionary", translation),
        ("one number per stdin line using '-'", stdin),
    ):
        print(f"    {'OK  ' if passed else '--  '} {label}"
              f"{'' if passed else ' (not demonstrated)'}")


def check_heap():
    if not shutil.which("valgrind"):
        print("    --   heap check skipped (valgrind not installed)")
        return True
    results = []
    command = [
        "valgrind", "--quiet", "--leak-check=full",
        "--errors-for-leak-kinds=definite,indirect,possible",
        "--error-exitcode=97",
    ]
    try:
        probe = subprocess.run(
            [*command, "/usr/bin/true"], capture_output=True, text=True, timeout=15,
        )
    except subprocess.TimeoutExpired:
        print("    --   heap check skipped (Valgrind startup timed out)")
        return True
    if probe.returncode != 0:
        print("    --   heap check skipped (Valgrind could not start)")
        print(probe.stderr.rstrip(), flush=True)
        return True

    print("  Heap cleanup")
    for args in (["0"], ["4294967296"], ["malformed.dict", "42"]):
        try:
            result = subprocess.run(
                [*command, "./rush-02", *args], stdout=subprocess.DEVNULL, timeout=15,
            )
            problem = "Valgrind reported memory errors or leaks" if result.returncode == 97 else None
            if result.returncode < 0:
                problem = f"terminated by signal {-result.returncode}"
        except subprocess.TimeoutExpired:
            problem = "timed out after 15 seconds"
        report(f"heap cleanup for {args!r}", problem)
        results.append(problem is None)
    return all(results)


def main():
    default = Path("numbers.dict")
    if not default.is_file():
        print("    FAIL expected the delivered default dictionary at numbers.dict")
        return 1
    zero = re.search(rb"^0 *: *([ -~]+)\n", default.read_bytes(), re.MULTILINE)
    if zero is None or not zero[1].strip():
        print("    FAIL missing a printable value for 0 in the delivered dictionary")
        return 1
    if not check("./rush-02", "delivered default dictionary", ["0"], zero[1].strip() + b"\n"):
        return 1

    # The shell runner supplies a private copy of the delivery directory.
    write_dictionary(default, REFERENCE)
    alternate = dict(reversed(list(REFERENCE.items())))
    alternate.update({1: "first-box", 3: "third:  box!", 20: "hey everybody !",
                      999: "extra entry"})
    write_dictionary("alternate.dict", alternate, spaced=True)
    Path("malformed.dict").write_bytes(
        Path("numbers.dict").read_bytes() + b"999 missing colon\n"
    )
    write_dictionary("translated.dict", {**REFERENCE, 40: "quarenta", 2: "dois"})
    if not mandatory() or not check_heap():
        print("  Optional features skipped because mandatory checks failed")
        return 1
    bonus()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
