#!/bin/bash

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../../../utils/shell_helpers.sh"

if [ ! -d ../ex00 ] || [ -L ../ex00 ] || [ ! -f ../ex00/Makefile ]; then
    fail_test "Expected ex00/ with a Makefile"
    finish_shell_tests
fi
if [ -n "$(find ../ex00 -type l -print -quit)" ]; then
    fail_test "Deliver the actual sources, headers and resources in ex00/ rather than symbolic links"
    finish_shell_tests
fi
for tool in make nm python3 timeout; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        fail_test "Rush02 test dependency not found: $tool"
    fi
done
[ "$ERRORS" -eq 0 ] || finish_shell_tests

build="$(mktemp -d)" || exit 1
trap 'rm -rf -- "$build"' EXIT
cp -R ../ex00 "$build/src" || exit 1
cd "$build/src" || exit 1

if ! timeout 15s make fclean || [ -e rush-02 ]; then
    fail_test "make fclean must remove rush-02"
    finish_shell_tests
fi
if ! timeout 15s make || [ ! -f rush-02 ] || [ ! -x rush-02 ]; then
    fail_test "make must compile the delivered sources and headers into rush-02"
    finish_shell_tests
fi
pass_test "make fclean followed by make builds rush-02"

if ! nm -uP ./rush-02 > "$build/symbols"; then
    fail_test "Could not inspect external references in rush-02"
    finish_shell_tests
fi
forbidden="$(awk '
    $2 ~ /^[Uwv]$/ {
        name = $1
        sub(/@.*/, "", name)
        if (name !~ /^_?(write|malloc|free|open|read|close)$/ &&
            name !~ /^(__libc_start_main|__cxa_finalize|__stack_chk_fail|__gmon_start__|_ITM_deregisterTMCloneTable|_ITM_registerTMCloneTable|_dyld_stub_binder)$/)
            print name
    }
' "$build/symbols" | sort -u | paste -sd ' ' -)"
if [ -n "$forbidden" ]; then
    fail_test "Unauthorized external symbols: $forbidden"
    finish_shell_tests
fi
pass_test "External references comply with the Rush02 function list"

if ! python3 "$SCRIPT_DIR/check_cases.py"; then
    fail_test "Rush02 mandatory behavior"
fi
if timeout 15s make fclean && [ ! -e rush-02 ]; then
    pass_test "make fclean removes the executable"
else
    fail_test "make fclean must remove rush-02"
fi
finish_shell_tests
