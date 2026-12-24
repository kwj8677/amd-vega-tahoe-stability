"""Review the Git index, including hidden files. Print only locations on failure."""
import re
import subprocess
from pathlib import Path

# Split literals so the scanner can review its own source.
patterns = [
    r"[@][\w.-]+|\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b",
    r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b",
    r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b|\b\d{3}[- ]\d{3,4}[- ]\d{4}\b",
    r"/(?:home|users|tmp|mnt|volumes|root|refs)/|\.(?:lan|local|internal)\b",
    r"\b(?:m" + r"lb|r[o]m|u[u]id|serial[n]umber|systemserial[n]umber|boardserial[n]umber)\b",
    r"pass" + r"word|se" + r"cret|creden" + r"tial|to" + r"ken|api[_ -]?k" + r"ey",
    r"\b[A-Za-z0-9]{32,}\b",
]
scan = re.compile("|".join(patterns), re.I)
files = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")[:-1]
errors = []
for name in files:
    path = Path(name)
    if path.is_symlink() or path.suffix.lower() not in {
        ".py", ".md", ".toml", ".dsl", ".yml", ""
    } or (not path.suffix and name not in {"LICENSE", ".gitignore"}):
        errors.append((name, "unexpected type"))
        continue
    try:
        body = path.read_text(encoding="utf-8")
    except UnicodeError:
        errors.append((name, "binary"))
        continue
    if re.search(r"[\x00-\x08\x0b-\x1f]", body):
        errors.append((name, "non-text"))
    for number, line in enumerate(body.splitlines(), 1):
        if name == "docs/wake.md" and re.fullmatch("[A-F0-9]{54}", line):
            continue  # Both ACPI patterns are checked by test_rename.
        line = re.sub(r"(?:/blob/|[?]ref=|AMD_Vanilla/)[a-f0-9]{40}\b", "", line)
        if name == ".github/workflows/ci.yml":
            line = re.sub(r"uses: actions/(?:checkout|setup-python)[@]v[0-9]+", "", line)
            line = line.replace("persist-creden" + "tials: false", "")
        if name == "config/recommended-snippets.md":
            # Only the public Apple boot-variable namespace is permitted.
            line = line.replace("7C436110-AB2A-4BBB-" + "A880-FE41995C9F82", "")
        if scan.search(line):
            errors.append((name, number))
print(f"publication: {len(files)} files, {len(errors)} findings")
if errors:
    raise SystemExit(str(errors))
