import os
import pty
import subprocess
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
DISPATCH_SCRIPT = REPO_ROOT / "scripts" / "dispatch-worker.sh"


def _extract_use_gui_tab_block() -> str:
    lines = DISPATCH_SCRIPT.read_text(encoding="utf-8").splitlines()
    block_lines = []
    capturing = False
    for line in lines:
        if line.startswith("# Default USE_GUI_TAB"):
            capturing = True
        if capturing:
            block_lines.append(line)
            if line.strip() == "fi":
                break
    assert block_lines, "Could not locate USE_GUI_TAB block in dispatch-worker.sh"
    return "\n".join(block_lines)


def _eval_use_gui_tab(
    builder_visible_tab: str,
    display: str = "",
    wayland_display: str = "",
    terminal_bin: str = "/usr/bin/ptyxis",
    amase_gui_tab: str | None = None,
    tty: bool = False,
) -> str:
    """Extract and evaluate the USE_GUI_TAB block from dispatch-worker.sh."""
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "BUILDER_VISIBLE_TAB": builder_visible_tab,
        "TERMINAL_BIN": terminal_bin,
        "DISPLAY": display,
        "WAYLAND_DISPLAY": wayland_display,
    }
    if amase_gui_tab is not None:
        env["AMASE_GUI_TAB"] = amase_gui_tab

    script = _extract_use_gui_tab_block() + '\necho "$USE_GUI_TAB"\n'
    if not tty:
        result = subprocess.run(
            ["bash", "-c", script],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip()

    master, slave = pty.openpty()
    proc = subprocess.Popen(
        ["bash", "-c", script],
        env=env,
        stdin=slave,
        stdout=slave,
        stderr=slave,
        close_fds=True,
    )
    os.close(slave)
    chunks = []
    while True:
        try:
            data = os.read(master, 1024)
        except OSError:
            break
        if not data:
            break
        chunks.append(data)
    proc.wait(timeout=5)
    os.close(master)
    output = b"".join(chunks).decode("utf-8", errors="replace").strip()
    return output.splitlines()[-1].strip() if output else ""


class TestDispatchGuiTab(unittest.TestCase):
    def test_interactive_defaults_to_1_with_x11_display(self) -> None:
        self.assertEqual(_eval_use_gui_tab("true", display=":0", tty=True), "1")

    def test_interactive_defaults_to_1_with_wayland_display(self) -> None:
        self.assertEqual(_eval_use_gui_tab("true", wayland_display="wayland-0", tty=True), "1")

    def test_noninteractive_defaults_to_0_even_with_display(self) -> None:
        self.assertEqual(_eval_use_gui_tab("true", display=":0", tty=False), "0")

    def test_noninteractive_explicit_gui_override_forces_1(self) -> None:
        self.assertEqual(_eval_use_gui_tab("true", display=":0", amase_gui_tab="1", tty=False), "1")

    def test_defaults_to_0_when_no_display(self) -> None:
        self.assertEqual(_eval_use_gui_tab("true", tty=True), "0")

    def test_defaults_to_0_when_terminal_bin_empty(self) -> None:
        self.assertEqual(_eval_use_gui_tab("true", display=":0", terminal_bin="", tty=True), "0")

    def test_defaults_to_0_when_builder_visible_tab_false(self) -> None:
        self.assertEqual(_eval_use_gui_tab("false", display=":0", tty=True), "0")

    def test_respects_amase_gui_tab_0_override(self) -> None:
        self.assertEqual(_eval_use_gui_tab("true", display=":0", amase_gui_tab="0", tty=True), "0")


if __name__ == "__main__":
    unittest.main()
