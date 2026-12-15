from pathlib import Path

from tools.check_runbooks import check_file, check_index, main

GOOD = """# Disk full on the log server

**Type:** incident

## Symptoms
x
## Impact
x
## Diagnosis
x
## Root cause
x
## Fix
x
## Prevention
x
"""


def write(tmp_path: Path, text: str, name: str = "r.md") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_good_runbook_passes(tmp_path):
    assert check_file(write(tmp_path, GOOD)) == []


def test_missing_section_is_reported(tmp_path):
    text = GOOD.replace("## Prevention\nx\n", "")
    assert check_file(write(tmp_path, text)) == ["missing section '## Prevention'"]


def test_checklist_type_uses_its_own_sections(tmp_path):
    text = "# Move\n\n**Type:** checklist\n\n## Before\n## Cutover\n## Rollback\n## After\n"
    assert check_file(write(tmp_path, text)) == []


def test_missing_type_line(tmp_path):
    problems = check_file(write(tmp_path, "# Title\n\n## Symptoms\n"))
    assert any("Type" in p for p in problems)


def test_account_id_arn_email_and_ip_are_rejected(tmp_path):
    bad = GOOD + (
        "account 123456789012, arn:aws:iam::123456789012:role/x, ops@corp.org, host 10.1.2.3\n"
    )
    joined = " | ".join(check_file(write(tmp_path, bad)))
    for expected in ("12-digit", "real ARN", "e-mail", "IPv4"):
        assert expected in joined


def test_placeholder_arn_and_metadata_address_are_fine(tmp_path):
    ok = GOOD + "arn:aws:secretsmanager:REGION:ACCOUNT:secret:app:KEY::\nhttp://169.254.169.254/x\n"
    assert check_file(write(tmp_path, ok)) == []


def test_unknown_host_is_rejected(tmp_path):
    bad = GOOD + "see https://intranet.corp.example.org/page\n"
    assert any("allow-list" in p for p in check_file(write(tmp_path, bad)))


def test_index_must_link_every_runbook(tmp_path):
    (tmp_path / "runbooks").mkdir()
    write(tmp_path / "runbooks", GOOD, "one.md")
    readme = write(tmp_path, "no links here", "README.md")
    assert check_index(readme, tmp_path / "runbooks") == ["README.md does not link runbooks/one.md"]


def test_main_exit_codes(tmp_path):
    (tmp_path / "runbooks").mkdir()
    write(tmp_path / "runbooks", GOOD, "one.md")
    write(tmp_path, "[one](runbooks/one.md)", "README.md")
    assert main(["x", str(tmp_path)]) == 0
    write(tmp_path / "runbooks", "# t\n", "two.md")
    assert main(["x", str(tmp_path)]) == 1


def test_shipped_templates_contain_every_required_section():
    from tools.check_runbooks import REQUIRED

    root = Path(__file__).resolve().parent.parent
    for kind, sections in REQUIRED.items():
        text = (root / "templates" / f"{kind}.md").read_text(encoding="utf-8")
        assert f"**Type:** {kind}" in text
        for name in sections:
            assert f"## {name}" in text


def test_real_runbooks_pass_the_checker():
    root = Path(__file__).resolve().parent.parent
    assert main(["x", str(root)]) == 0
