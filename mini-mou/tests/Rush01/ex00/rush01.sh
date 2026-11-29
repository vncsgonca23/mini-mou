#!/bin/bash

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../../../utils/shell_helpers.sh"

EX_DIR="../ex00"
if [ ! -d "$EX_DIR" ] || [ -L "$EX_DIR" ]; then
    fail_test "Expected a real delivery directory ex00/"
    finish_shell_tests
fi

for tool in cc nm python3; do
    if ! command -v "$tool" >/dev/null; then
        fail_test "Rush01 tests require $tool"
    fi
done
if [ "$ERRORS" -ne 0 ]; then
    finish_shell_tests
fi

# Only top-level C sources participate in the subject's *.c build.
shopt -s nullglob
sources=("$EX_DIR"/*.c)
if [ "${#sources[@]}" -eq 0 ]; then
    fail_test "No C source files found directly in ex00/"
fi
while IFS= read -r -d '' entry; do
    relative="${entry#"$EX_DIR"/}"
    if [ -L "$entry" ]; then
        fail_test "Delivery entry must not be a symlink: $relative"
    elif [ -d "$entry" ]; then
        continue
    elif [ -f "$entry" ]; then
        case "$relative" in
            *.h) continue ;;
            */*|.*) ;;
            *.c) continue ;;
        esac
        fail_test "Unexpected delivery file: $relative"
    else
        fail_test "Expected a regular source or header: $relative"
    fi
done < <(find "$EX_DIR" -mindepth 1 -print0)
if [ "$ERRORS" -ne 0 ]; then
    finish_shell_tests
fi
pass_test "ex00/ contains C sources and optional headers"

build_dir="$(mktemp -d)" || exit 1
trap 'rm -rf -- "$build_dir"' EXIT
binary="$build_dir/rush01"
if ! (cd "$EX_DIR" && cc -Wall -Wextra -Werror -o "$binary" ./*.c); then
    fail_test "Could not build with cc -Wall -Wextra -Werror (check sources and headers)"
    finish_shell_tests
fi
pass_test "Sources and included headers compile and link with the subject flags"

if ! nm -u "$binary" > "$build_dir/symbols"; then
    fail_test "Could not inspect external symbols with nm"
    finish_shell_tests
fi

forbidden=()
platform="$(uname -s)"
while IFS= read -r symbol; do
    symbol="${symbol%%@*}"
    if [ "$platform" = Darwin ]; then
        symbol="${symbol#_}"
    fi
    case "$symbol" in
        write|malloc|free) ;;
        __libc_start_main|__cxa_finalize|__stack_chk_fail|__stack_chk_guard|__gmon_start__) ;;
        _ITM_deregisterTMCloneTable|_ITM_registerTMCloneTable|dyld_stub_binder) ;;
        *) forbidden+=("$symbol") ;;
    esac
done < <(awk 'NF { print $NF }' "$build_dir/symbols")
if [ "${#forbidden[@]}" -ne 0 ]; then
    fail_test "Unauthorized external symbols: ${forbidden[*]} (allowed: write, malloc, free)"
    finish_shell_tests
fi
pass_test "External function check passed (write, malloc, free)"

if [ "${MINI_ASAN:-0}" = 1 ]; then
    if ! (cd "$EX_DIR" && cc -Wall -Wextra -Werror -fsanitize=address,undefined \
            -fno-omit-frame-pointer -g -o "$binary" ./*.c); then
        fail_test "Could not build the sanitizer version"
        finish_shell_tests
    fi
    export ASAN_OPTIONS=detect_leaks=1
    export UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=1
fi

python3 "$SCRIPT_DIR/check_rush01.py" "$binary"
