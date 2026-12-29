import logging
import re


class TextModifier:
    """Modifier for general text files."""

    filepath = None
    lines = None
    current_line = -1

    def _check_opened(self):
        if self.lines is None:
            logging.error("File not opened: please open a file first")
            raise ValueError("File not opened: please open a file first")

    def commit(self):
        self.current_line = -1

    def save(self):
        self._check_opened()
        with open(self.filepath, "w", encoding="utf-8") as f:
            f.writelines(self.lines)

        logging.info(f"File saved: {self.filepath}")
        self.current_line = -1

    def open(self, filepath):
        logging.info(f"Opening file: {filepath}")
        self.filepath = filepath
        with open(filepath, "r", encoding="utf-8") as f:
            self.lines = f.readlines()
        self.current_line = -1
        return self

    def searchNextLineByRegex(self, regex_str):
        self._check_opened()
        for index, line in enumerate(
            self.lines[self.current_line + 1 :], start=self.current_line + 1
        ):
            if re.search(regex_str, line):
                self.current_line = index
                return self
        logging.error(f"No search result for {regex_str} found in file {self.filepath}")
        raise ValueError(
            f"No search result for {regex_str} found in file {self.filepath}"
        )

    def up(self, n=1):
        self._check_opened()
        if self.current_line - n < 0:
            logging.error("Cannot move up: exceeding the top of the file")
            raise ValueError("Cannot move up: exceeding the top of the file")
        self.current_line -= n
        return self

    def down(self, n=1):
        self._check_opened()
        if self.current_line + n >= len(self.lines):
            logging.error("Cannot move down: exceeding the bottom of the file")
            raise ValueError("Cannot move down: exceeding the bottom of the file")
        self.current_line += n
        return self

    def appendLineAfter(self, text, indent=0, end="\n"):
        self._check_opened()
        self.lines.insert(self.current_line + 1, " " * indent + text + end)
        self.current_line += 1
        return self

    def appendBatchLinesAfter(self, text: str, indent=0, end="\n", noTailNewline=True):
        self._check_opened()
        if noTailNewline:
            text = text.rstrip("\n")
        for line in text.split("\n"):
            self.lines.insert(self.current_line + 1, " " * indent + line + end)
            self.current_line += 1
        return self

    def appendBefore(self, text, indent=0, end="\n"):
        self._check_opened()
        self.lines.insert(self.current_line, " " * indent + text + end)
        return self

    def replaceBy(self, text, end="\n", auto_indent=False, indent=0):
        self._check_opened()
        indent = " " * indent
        if auto_indent:
            indent = self.lines[self.current_line].split(
                self.lines[self.current_line].strip()
            )[0]

        self.lines[self.current_line] = indent + text + end
        return self

    def deleteLines(self, n=1):
        self._check_opened()
        if self.current_line < 0 or self.current_line + n >= len(self.lines):
            logging.error("Cannot delete lines: exceeding the file boundaries")
            raise ValueError("Cannot delete lines: exceeding the file boundaries")
        del self.lines[self.current_line : self.current_line + n]
        self.current_line -= 1
        return self


class ENVFileModifier(TextModifier):
    """Modifier for .env files."""

    def __init__(self):
        super().__init__()

    def update_env_var(self, key, value):
        self._check_opened()
        for index, line in enumerate(self.lines):
            if not line.strip().startswith("#") and line.split("=")[0].strip() == key:
                new_value = self._convert_value(value)
                self.lines[index] = f"{key}={new_value}\n"
                return self
        logging.error(f"No key {key} found in file {self.filepath}")
        raise ValueError(f"No key {key} found in file {self.filepath}")

    def batch_update_env_vars(self, updates):
        self._check_opened()
        updates = set(updates.items())
        for index in range(len(self.lines)):
            line = self.lines[index]
            if line.startswith("#") or line == "\n":
                continue
            # if key is found in updates, update the value
            for key, value in updates:
                if line.split("=")[0].strip() == key:
                    new_value = self._convert_value(value)
                    print(f"Updating {key}={new_value}")
                    self.lines[index] = f"{key}={new_value}\n"
                    updates.remove((key, value))
                    break
        if updates:
            logging.warning(
                f"Following keys are not found in file {self.filepath}: {updates}"
            )
        return self

    def append_env_var(self, key, value, comment=None, newline_before_append=True):
        self._check_opened()
        if newline_before_append:
            self.lines.append("\n")
        if comment:
            self.lines.append(f"# {comment}\n")
        new_value = self._convert_value(value)
        self.lines.append(f"{key}={new_value}\n")
        return self

    def batch_append_env_vars(
        self, new_vars, group_comment=None, newline_before_append=True
    ):
        self._check_opened()
        if newline_before_append:
            self.lines.append("\n")
        if group_comment:
            self.lines.append(f"# {group_comment}\n")
        for key, value in new_vars.items():
            new_value = self._convert_value(value)
            self.lines.append(f"{key}={new_value}\n")
        return self

    def _convert_value(self, value):
        if isinstance(value, str):
            return value  # No quotes - Docker Compose will handle values correctly
        elif isinstance(value, bool):
            return str(value).lower()
        return str(value)
