import re                                            # regular expressions: pattern matching in text


def parse_diff(diff_text: str) -> dict[str, list[int]]:
    result: dict[str, list[int]] = {}                # file path -> list of added line numbers
    current_file = None                              # which file we are inside (None = none/skip)
    new_line = 0                                     # the new-file line number we are on

    for line in diff_text.splitlines():              # one line of the diff at a time
        if line.startswith("diff --git"):            # a new file section starts
            current_file = None                      # forget the previous file
            new_line = 0
        elif line.startswith("+++ "):                # header with the new file's path
            path = line[len("+++ "):]                # cut off the "+++ " prefix
            if path == "/dev/null":                  # deleted file: nothing to review
                current_file = None
            else:
                current_file = path[2:]              # drop the "b/" prefix, e.g. "b/greet.py" -> "greet.py"
                result[current_file] = []            # start an empty list for this file
        elif line.startswith("@@"):                  # a hunk header
            new_line = int(re.search(r"\+(\d+)", line).group(1))   # find "+1" and take the number 1

        elif line.startswith("+") and current_file is not None:
            result[current_file].append(new_line)
            new_line += 1
        elif line.startswith(" ") and current_file is not None:
            new_line += 1
    return result                                    # give back the finished dict