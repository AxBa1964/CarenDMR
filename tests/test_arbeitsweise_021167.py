"""0.2.1.167: main ist der einzige Stand; offene Punkte bleiben kurz."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_claude_md_regelt_main_als_einzigen_stand() -> None:
    text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert "**`main` ist der einzige gültige Stand.**" in text
    assert "git push origin HEAD:main" in text
    assert "Niemals force-push auf `main`" in text
    assert "nicht auf `main`)" not in text


def test_offene_punkte_bleiben_kurz() -> None:
    lines = (ROOT / "docs" / "offene-punkte.md").read_text(encoding="utf-8").splitlines()
    assert len(lines) <= 250, len(lines)


def test_digifunk_punkte_bleiben_kurz() -> None:
    lines = (ROOT / "docs" / "offene-punkte-digifunk.md").read_text(encoding="utf-8").splitlines()
    assert len(lines) <= 250, len(lines)   # 150 → 250 (Nutzer 07.12.2026: keine technische Grenze)
