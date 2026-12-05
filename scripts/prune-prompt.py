#!/usr/bin/env python3
import re
import sys

_NOCOMPRESS_RE = re.compile(
    r"<!--\s*nocompress\s*-->.*?<!--\s*/nocompress\s*-->",
    flags=re.DOTALL | re.IGNORECASE,
)


def prune_prompt(content: str) -> str:
    """Prune comments, trailing spaces, and extra blank lines outside nocompress blocks."""
    preserved: list[str] = []
    sentinel_prefix = "__AMASE_NOCOMPRESS_"
    while sentinel_prefix in content:
        sentinel_prefix = f"_{sentinel_prefix}"

    def _stash(match: re.Match[str]) -> str:
        token = f"{sentinel_prefix}{len(preserved)}__"
        preserved.append(match.group(0))
        return token

    content = _NOCOMPRESS_RE.sub(_stash, content)
    # Remove markdown comments <!-- ... -->
    content = re.sub(r"<!--.*?-->", "", content, flags=re.DOTALL)
    # Strip trailing whitespace on each line
    lines = content.splitlines()
    lines = [line.rstrip() for line in lines]
    # Collapse multiple blank lines to a single blank line
    result: list[str] = []
    prev_blank = False
    for line in lines:
        is_blank = line.strip() == ""
        if is_blank and prev_blank:
            continue
        prev_blank = is_blank
        result.append(line)
    output = "\n".join(result)
    for idx, block in enumerate(preserved):
        output = output.replace(f"{sentinel_prefix}{idx}__", block)
    return output


def main() -> None:
    input_text = sys.stdin.read()
    output = prune_prompt(input_text)
    sys.stdout.write(output)


if __name__ == "__main__":
    main()