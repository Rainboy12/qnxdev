"""mkifs buildfile validator for QNX SDP 8.0.

Grammar and attribute set grounded in the public QNX documentation:
- mkifs Utilities Reference
  (https://www.qnx.com/developers/docs/6.3.2/neutrino/utilities/m/mkifs.html)
- "Making an OS Image" / "Building Embedded Systems"
  (https://www.qnx.com/developers/docs/6.3.0SP3/neutrino/building/building_nto.html)
- "Appendix: Sample Buildfiles"
  (https://www.qnx.com/developers/docs/6.4.0/neutrino/building/config.html)

Line form:  [attributes] file_specification
  - '#' starts a comment, but only when preceded by a space (or at line
    start); anything between it and end of line is ignored.
  - Attributes in [square brackets]; several attributes share ONE pair of
    brackets, e.g. [uid=5 gid=5]. Two bracket groups on one line is wrong.
  - An attribute on a line by itself applies to all subsequent files.
  - Inline files:  name = { ... }  (braces must balance).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Boolean attributes take a +/- prefix; the rest take key=value.
BOOLEAN_ATTRS = {
    "autolink", "bigendian", "compress", "followlink",
    "keeplinked", "optional", "raw", "script",
}
VALUE_ATTRS = {
    "cd", "chain", "code", "data", "dperms", "filter", "gid", "image",
    "linker", "module", "perms", "physical", "prefix", "ram", "search",
    "type", "uid", "virtual",
}
KNOWN_ATTRS = BOOLEAN_ATTRS | VALUE_ATTRS

# CPU names mkifs accepts in [virtual=<cpu>,...] for QNX SDP 8.0 targets.
KNOWN_CPUS = {"aarch64le", "x86_64", "armv7", "armv8"}

# File types mkifs documents for [type=...]. Only "link" is documented in
# the public references used here; anything else is a warning, not an error.
KNOWN_TYPES = {"link"}


@dataclass
class Issue:
    level: str  # "error" or "warning"
    line: int
    message: str

    def __str__(self) -> str:
        return f"{self.level.upper()} line {self.line}: {self.message}"


@dataclass
class BuildfileReport:
    path: str
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    files: list = field(default_factory=list)      # file specs found
    bootfile: str | None = None                    # virtual= cpu value
    has_script: bool = False

    @property
    def ok(self) -> bool:
        return not self.errors

    def summary(self) -> str:
        status = "OK" if self.ok else "FAILED"
        lines = [f"buildfile: {self.path} -> {status} "
                 f"({len(self.errors)} errors, {len(self.warnings)} warnings)"]
        for issue in self.errors + self.warnings:
            lines.append(f"  {issue}")
        if self.bootfile:
            lines.append(f"  bootfile cpu: {self.bootfile}")
        lines.append(f"  files listed: {len(self.files)}")
        return "\n".join(lines)


_ATTR_RE = re.compile(r"\[([^\]]*)\]")
_COMMENT_RE = re.compile(r"(^|\s)#")


def _strip_comment(line: str) -> tuple[str, bool]:
    """Return (code part, had_glued_hash). A '#' glued to a token is an error
    per the mkifs docs: there must be a space between a command and '#'."""
    m = _COMMENT_RE.search(line)
    if m:
        return line[: m.start(1) if m.group(1) else 0].rstrip(), False
    if "#" in line:
        return line, True
    return line, False


def _parse_attrs(text: str, lineno: int, report: BuildfileReport) -> None:
    for tok in text.split():
        m = re.match(r"^([+-]?)([a-z]+)(?:=(.*))?$", tok)
        if not m:
            report.errors.append(Issue("error", lineno,
                                       f"malformed attribute token '{tok}'"))
            continue
        sign, name, value = m.groups()
        if name not in KNOWN_ATTRS:
            report.errors.append(Issue("error", lineno,
                                       f"unknown mkifs attribute '{name}'"))
            continue
        if name in BOOLEAN_ATTRS:
            if value is not None:
                report.errors.append(Issue(
                    "error", lineno,
                    f"boolean attribute '{name}' takes no value"))
            if sign not in ("+", "-"):
                report.errors.append(Issue(
                    "error", lineno,
                    f"boolean attribute '{name}' needs a + or - prefix"))
        else:
            if sign:
                report.errors.append(Issue(
                    "error", lineno,
                    f"value attribute '{name}' takes no + or - prefix"))
            if value is None or value == "":
                report.errors.append(Issue(
                    "error", lineno,
                    f"attribute '{name}' needs a value"))
                continue
            _check_value(name, value, lineno, report)


def _check_value(name: str, value: str, lineno: int,
                 report: BuildfileReport) -> None:
    if name in ("uid", "gid"):
        if not value.isdigit():
            report.errors.append(Issue(
                "error", lineno, f"{name}='{value}' must be numeric"))
    elif name in ("perms", "dperms"):
        if not re.fullmatch(r"[0-7]{3,4}", value):
            report.errors.append(Issue(
                "error", lineno,
                f"{name}='{value}' must be an octal mode like 0755"))
    elif name == "virtual":
        parts = value.split(",")
        cpu = parts[0]
        if cpu not in KNOWN_CPUS:
            report.warnings.append(Issue(
                "warning", lineno,
                f"virtual cpu '{cpu}' is not a known QNX 8.0 cpu "
                f"({sorted(KNOWN_CPUS)})"))
        if len(parts) < 2 or not parts[1].strip():
            report.errors.append(Issue(
                "error", lineno,
                "[virtual=<cpu>] must name the bootfile, e.g. "
                "[virtual=aarch64le,raw] — mkifs reads the text after '=' "
                "as the bootfile name and looks for '<cpu>.boot' otherwise"))
        report.bootfile = cpu
    elif name == "type":
        if value not in KNOWN_TYPES:
            report.warnings.append(Issue(
                "warning", lineno,
                f"unknown file type '{value}' (documented: link)"))
    elif name == "data":
        if value not in ("copy",):
            report.warnings.append(Issue(
                "warning", lineno,
                f"unusual data='{value}' (documented: copy)"))


def check_buildfile(path: str) -> BuildfileReport:
    """Validate a mkifs buildfile. Returns a report; .ok is False on error."""
    report = BuildfileReport(path=path)
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            raw_lines = fh.readlines()
    except OSError as exc:
        report.errors.append(Issue("error", 0, f"cannot read file: {exc}"))
        return report

    brace_depth = 0
    brace_start = 0
    seen_virtual = 0
    seen_bootstrap = False
    seen_procnto = False
    seen_startup = False
    seen_libc = False
    seen_data_copy = False
    pending_attrs: list[str] = []  # attrs on their own line, apply forward
    in_bootstrap = False
    in_script = False

    for lineno, raw in enumerate(raw_lines, 1):
        line, glued_hash = _strip_comment(raw.rstrip("\n"))
        if glued_hash:
            report.errors.append(Issue(
                "error", lineno,
                "'#' must be preceded by a space to start a comment"))
        stripped = line.strip()
        if not stripped:
            continue

        # Inside .script, [+session] is a script directive (makes the
        # program the session leader), not a mkifs file attribute.
        if in_script and stripped.startswith("[+session]"):
            continue

        # Track inline-file braces:  name = { ... }
        if "{" in stripped:
            if "=" not in stripped.split("{", 1)[0]:
                report.errors.append(Issue(
                    "error", lineno,
                    "inline file '{' must follow 'name ='"))
            brace_depth += stripped.count("{")
            brace_start = brace_start or lineno
        if "}" in stripped:
            brace_depth -= stripped.count("}")
            if brace_depth < 0:
                report.errors.append(Issue(
                    "error", lineno, "unmatched closing brace '}'"))
                brace_depth = 0

        # Split leading [attr] groups from the file spec.
        groups = _ATTR_RE.findall(stripped)
        rest = _ATTR_RE.sub("", stripped, count=0).strip()
        bracket_count = stripped.count("[")
        if bracket_count > 1 and len(groups) > 1:
            report.errors.append(Issue(
                "error", lineno,
                "multiple [..] groups on one line; combine attributes "
                "into one pair of brackets, e.g. [uid=5 gid=5]"))
        if bracket_count != len(groups):
            report.errors.append(Issue(
                "error", lineno, "unbalanced '[' in attribute list"))

        attrs_text = " ".join(groups)
        for group in groups:
            _parse_attrs(group, lineno, report)
        if "virtual=" in attrs_text:
            seen_virtual += 1
        if "data=copy" in attrs_text:
            seen_data_copy = True
        if "+script" in attrs_text or "script" in attrs_text.split():
            report.has_script = True

        # A line with only attributes modifies subsequent files.
        if not rest:
            pending_attrs.append(attrs_text)
            continue

        # Inline-file header:  .bootstrap = {  /  .script = {
        m = re.match(r"^(\S+)\s*=\s*\{$", rest)
        if m:
            name = m.group(1)
            if name == ".bootstrap":
                seen_bootstrap = True
                in_bootstrap = True
                in_script = False
            elif name == ".script":
                in_script = True
                in_bootstrap = False
            else:
                report.files.append(name)
            continue
        if rest == "}":
            in_bootstrap = in_script = False
            continue

        # Inside .bootstrap / .script, lines are commands, not files.
        if in_bootstrap:
            tokens = rest.split()
            if any(t.startswith("startup-") for t in tokens):
                seen_startup = True
            if any(t == "procnto" or t.startswith("procnto-")
                   for t in tokens):
                seen_procnto = True
            continue
        if in_script:
            continue

        # Plain file spec: [type=link] /target=/source  or  filename
        if "type=link" in attrs_text:
            if "=" not in rest:
                report.errors.append(Issue(
                    "error", lineno,
                    "[type=link] needs target=source, e.g. "
                    "/dev/console=/dev/ser1"))
            else:
                target, source = rest.split("=", 1)
                if not target.strip() or not source.strip():
                    report.errors.append(Issue(
                        "error", lineno,
                        "[type=link] target and source must both be non-empty"))
        else:
            if "=" in rest and not rest.startswith("="):
                report.errors.append(Issue(
                    "error", lineno,
                    f"unexpected '=' in file spec '{rest}' "
                    "(only [type=link] lines use target=source)"))
        report.files.append(rest.split()[0])
        if rest.split()[0] in ("libc.so", "libc.so.2"):
            seen_libc = True

    if brace_depth > 0:
        report.errors.append(Issue(
            "error", brace_start,
            f"unclosed '{{' starting at line {brace_start}"))

    if seen_virtual == 0:
        report.errors.append(Issue(
            "error", 0, "missing [virtual=<cpu>,...] .bootstrap bootfile"))
    elif seen_virtual > 1:
        report.errors.append(Issue(
            "error", 0,
            f"{seen_virtual} [virtual=...] bootfiles found; exactly one "
            "is expected"))
    if not seen_bootstrap:
        report.errors.append(Issue(
            "error", 0, "missing .bootstrap = { ... } section"))
    if seen_bootstrap and not seen_startup:
        report.errors.append(Issue(
            "error", 0,
            ".bootstrap must start a startup-* binary "
            "(e.g. startup-qemu-virt for the QEMU aarch64le target)"))
    if seen_bootstrap and not seen_procnto:
        report.errors.append(Issue(
            "error", 0, ".bootstrap must start procnto (the QNX microkernel)"))
    if not report.has_script:
        report.warnings.append(Issue(
            "warning", 0,
            "no [+script] .script section; the image will boot with no "
            "startup script (no drivers, no shell)"))
    if not seen_libc:
        report.warnings.append(Issue(
            "warning", 0,
            "libc.so is not listed; nearly every QNX driver and program "
            "needs the C shared library in the image"))
    if not seen_data_copy and report.files:
        report.warnings.append(Issue(
            "warning", 0,
            "no [data=copy] found; executables that must run more than "
            "once need [data=copy] (see the mkifs docs)"))
    return report
