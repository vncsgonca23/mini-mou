"""Run the submitted Rush01 binary and check its grids against the clues."""

import os
import re
import subprocess
import sys


SUBJECT_CLUES = "4 3 2 1 1 2 2 2 4 3 2 1 1 2 2 2"
SUBJECT_GRID = b"1 2 3 4\n2 3 4 1\n3 4 1 2\n4 1 2 3\n"
AMBIGUOUS_CLUES = "3 3 1 2 2 1 3 3 3 3 1 2 2 1 3 3"
# No 4x4 Latin square satisfies these clues, although each opposite pair is feasible.
UNSATISFIABLE_CLUES = "1 3 1 2 2 1 3 3 3 3 1 2 2 1 3 3"


def visible(line):
    tallest = count = 0
    for height in line:
        if height > tallest:
            tallest = height
            count += 1
    return count


def viewpoints(rows):
    columns = list(zip(*rows))
    return [
        *map(visible, columns),
        *(visible(column[::-1]) for column in columns),
        *map(visible, rows),
        *(visible(row[::-1]) for row in rows),
    ]


def validate_grid(output, clues):
    size = len(clues) // 4
    row_pattern = rb"[1-9](?: [1-9]){%d}\n" % (size - 1)
    if re.fullmatch(b"(?:" + row_pattern + b"){%d}" % size, output) is None:
        return f"expected {size} rows of {size} single digits separated by spaces"

    rows = [tuple(map(int, line.split())) for line in output.splitlines()]
    heights = set(range(1, size + 1))
    if any(set(line) != heights for line in (*rows, *zip(*rows))):
        return f"every row and column must contain heights 1 through {size} once"

    actual = viewpoints(rows)
    if actual != clues:
        return f"viewpoints do not match (expected {clues}, got {actual})"
    return None


def run_case(binary, label, arguments, clues=None, expected=None):
    try:
        result = subprocess.run(
            [binary, *arguments], capture_output=True, timeout=5, check=False
        )
    except subprocess.TimeoutExpired:
        print(f"  FAIL {label}: timed out after 5 seconds")
        return False

    if result.returncode < 0:
        problem = f"terminated by signal {-result.returncode}"
    elif clues is None:
        # The subject specifies the error text but leaves the output stream open.
        streams = (result.stdout, result.stderr)
        if streams in ((b"Error\n", b""), (b"", b"Error\n")):
            problem = None
        else:
            problem = f"expected only Error\\n, got stdout={streams[0][:180]!r}, stderr={streams[1][:180]!r}"
    elif result.returncode != 0 or result.stderr:
        problem = f"exit {result.returncode}, stderr={result.stderr[:180]!r}"
    elif expected is not None and result.stdout != expected:
        problem = f"expected {expected!r}, got {result.stdout[:180]!r}"
    else:
        problem = validate_grid(result.stdout, clues)

    if problem:
        print(f"  FAIL {label}: {problem}")
        return False
    print(f"  PASS {label}")
    return True


def clues_string(clues):
    return " ".join(map(str, clues))


def main(binary):
    print("  Mandatory 4x4")
    cases = [
        ("subject example", [SUBJECT_CLUES], list(map(int, SUBJECT_CLUES.split())), SUBJECT_GRID),
        ("multiple possible solutions", [AMBIGUOUS_CLUES], list(map(int, AMBIGUOUS_CLUES.split()))),
    ]
    # Reversing just one axis detects swapped viewpoints and transposed grids.
    mirrored = [line[::-1] for line in SUBJECT_GRID.splitlines()]
    clues = viewpoints([tuple(map(int, line.split())) for line in mirrored])
    cases.append(("mirrored 4x4 grid", [clues_string(clues)], clues))

    cases.extend((label, args) for label, args in [
        ("no argument", []),
        ("too many arguments", [SUBJECT_CLUES, "extra"]),
        ("empty argument", [""]),
        ("missing clue", [SUBJECT_CLUES.rsplit(" ", 1)[0]]),
        ("extra clue", [SUBJECT_CLUES + " 1"]),
        ("zero clue", ["0" + SUBJECT_CLUES[1:]]),
        ("out-of-range 4x4 clue", ["5" + SUBJECT_CLUES[1:]]),
        ("non-digit clue", ["x" + SUBJECT_CLUES[1:]]),
        ("multi-digit clue", ["04" + SUBJECT_CLUES[1:]]),
        ("missing separator", [SUBJECT_CLUES.replace(" ", "", 1)]),
        ("double space", [SUBJECT_CLUES.replace(" ", "  ", 1)]),
        ("tab separator", [SUBJECT_CLUES.replace(" ", "\t", 1)]),
        ("leading space", [" " + SUBJECT_CLUES]),
        ("trailing space", [SUBJECT_CLUES + " "]),
        ("trailing newline", [SUBJECT_CLUES + "\n"]),
        ("valid syntax but no solution", [UNSATISFIABLE_CLUES]),
    ])
    mandatory_ok = all([run_case(binary, *case) for case in cases])

    if os.environ.get("MINI_RUSH01_BONUS") != "1":
        print("  Bonus skipped (set MINI_RUSH01_BONUS=1 to test 5x5 through 9x9)")
        return 0 if mandatory_ok else 1
    if not mandatory_ok:
        print("  Bonus skipped because mandatory cases failed")
        return 1

    print("  Bonus 5x5 through 9x9")
    cases = []
    for size in range(5, 10):
        rows = [[(row - col) % size + 1 for col in range(size)] for row in range(size)]
        clues = viewpoints(rows)
        cases.append((f"valid {size}x{size} grid", [clues_string(clues)], clues))
    impossible = [1] * 20
    cases.append(("unsatisfiable 5x5", [clues_string(impossible)]))
    cases.append(("size above 9x9", [clues_string([1] * 40)]))
    return 0 if all([run_case(binary, *case) for case in cases]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
