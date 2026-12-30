"""Small visible test dashboard for FlashTix Part D."""

from __future__ import annotations

import os
import queue
import re
import json
import subprocess
import sys
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk


ROOT = Path(__file__).resolve().parents[1]


def load_api_token() -> str:
    if os.environ.get("API_TOKEN"):
        return os.environ["API_TOKEN"]
    env_file = ROOT / ".env"
    if not env_file.exists():
        return ""
    for line in env_file.read_text(encoding="utf-8").splitlines():
        if line.startswith("API_TOKEN="):
            return line[len("API_TOKEN=") :].strip().strip('"').strip("'")
    return ""


class SecurityTester:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("FlashTix Security Tester")
        self.root.geometry("900x650")
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.running = False
        self.passed = 0
        self.failed = 0
        self.completed = 0
        self.expected = 0
        self.test_rows: dict[str, str] = {}
        self.evidence_dir: Path | None = None
        self.base_url = tk.StringVar(value="http://127.0.0.1:8080")
        self.choices = {
            "Authentication + valid API flow": tk.BooleanVar(value=True),
            "Concurrent race + database check": tk.BooleanVar(value=True),
            "Browser flow (visible Chrome)": tk.BooleanVar(value=True),
            "Service exposure": tk.BooleanVar(value=True),
        }
        self._build()
        self.root.after(100, self._poll)

    def _build(self) -> None:
        outer = ttk.Frame(self.root, padding=14)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="FlashTix Security Tester", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(
            outer,
            text="Part D · API security · booking race · visible browser flow · service exposure",
        ).pack(anchor="w", pady=(2, 12))

        target = ttk.Frame(outer)
        target.pack(fill="x", pady=(0, 10))
        ttk.Label(target, text="Target application").pack(side="left")
        ttk.Entry(target, textvariable=self.base_url, width=48).pack(side="left", padx=8)

        tests = ttk.LabelFrame(outer, text="Select tests", padding=10)
        tests.pack(fill="x", pady=(0, 10))
        for label, variable in self.choices.items():
            ttk.Checkbutton(tests, text=label, variable=variable).pack(anchor="w", pady=2)

        actions = ttk.Frame(outer)
        actions.pack(fill="x", pady=(0, 10))
        self.run_button = ttk.Button(actions, text="Run selected tests", command=self.run_selected)
        self.run_button.pack(side="left")
        self.open_button = ttk.Button(actions, text="Open evidence folder", command=self.open_evidence, state="disabled")
        self.open_button.pack(side="left", padx=8)
        self.status = tk.StringVar(value="Ready. Docker Compose should already be running.")
        ttk.Label(actions, textvariable=self.status).pack(side="left", padx=12)
        self.progress = ttk.Progressbar(outer, mode="indeterminate")
        self.progress.pack(fill="x", pady=(0, 8))

        self.test_results = ttk.Treeview(outer, columns=("test", "result"), show="headings", height=5)
        self.test_results.heading("test", text="Test")
        self.test_results.heading("result", text="Live status")
        self.test_results.column("test", anchor="w", width=670)
        self.test_results.column("result", anchor="center", width=150)
        self.test_results.pack(fill="x", pady=(0, 8))

        results = ttk.LabelFrame(outer, text="Live test results", padding=8)
        results.pack(fill="both", expand=True)
        self.output = tk.Text(results, wrap="word", height=24, state="disabled", font=("Consolas", 9))
        scrollbar = ttk.Scrollbar(results, orient="vertical", command=self.output.yview)
        self.output.configure(yscrollcommand=scrollbar.set)
        self.output.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def _write(self, text: str) -> None:
        self.output.configure(state="normal")
        self.output.insert("end", text + "\n")
        self.output.see("end")
        self.output.configure(state="disabled")

    def run_selected(self) -> None:
        if self.running:
            return
        selected: list[str] = []
        if self.choices["Authentication + valid API flow"].get():
            selected.extend(["authentication", "workflow"])
        if self.choices["Concurrent race + database check"].get():
            selected.append("race")
        if self.choices["Browser flow (visible Chrome)"].get():
            selected.append("browser")
        if self.choices["Service exposure"].get():
            selected.append("exposure")
        if not selected:
            messagebox.showinfo("No tests selected", "Select at least one Part D test.")
            return

        token = load_api_token()
        if not token:
            messagebox.showerror("API token missing", "Set API_TOKEN in the project .env file first.")
            return

        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        self.evidence_dir = ROOT / "docs" / "security-evidence" / f"visual-{stamp}"
        self.evidence_dir.mkdir(parents=True, exist_ok=True)
        target = self.base_url.get().strip().rstrip("/")
        self.running = True
        self.passed = 0
        self.failed = 0
        self.completed = 0
        self.expected = len(selected)
        self.test_rows.clear()
        for row in self.test_results.get_children():
            self.test_results.delete(row)
        self.progress.stop()
        self.progress.configure(mode="determinate", maximum=max(self.expected, 1), value=0)
        self.run_button.configure(state="disabled")
        self.open_button.configure(state="disabled")
        self.status.set("Running… Selenium will open a visible Chrome window if selected.")
        self._write(f"Target: {target}")
        self._write(f"Evidence: {self.evidence_dir}")
        threading.Thread(target=self._worker, args=(token, target, selected), daemon=True).start()

    def _worker(self, token: str, target: str, selected: list[str]) -> None:
        assert self.evidence_dir is not None
        env = os.environ.copy()
        env["API_TOKEN"] = token
        env["BASE_URL"] = target
        env["EVIDENCE_DIR"] = str(self.evidence_dir)
        env["PYTHONUNBUFFERED"] = "1"
        log_path = self.evidence_dir / "live-console.txt"
        with log_path.open("w", encoding="utf-8") as log:
            install_code = self._run_process(
                [sys.executable, "-m", "pip", "install", "-r", "security/requirements.txt"],
                env,
                log,
                "Installing/checking test dependencies",
            )
            if install_code != 0:
                self.events.put(("done", (install_code, "Dependencies did not install", str(self.evidence_dir))))
                return
            files = [
                "security/test_api_security.py",
                "security/test_browser_flow.py",
                "security/test_service_exposure.py",
            ]
            report = self.evidence_dir / "pytest-report.html"
            command = [
                sys.executable,
                "-m",
                "pytest",
                "-v",
                "--capture=tee-sys",
                "--html",
                str(report),
                "--self-contained-html",
                "-o",
                "\n".join(
                    [
                        "markers=authentication: bearer-token checks",
                        "workflow: valid booking and cancel",
                        "race: concurrent booking",
                        "browser: visible Selenium flow",
                        "exposure: service checks",
                    ]
                ),
                "-m",
                " or ".join(selected),
                *files,
            ]
            code = self._run_process(command, env, log, "Running selected security tests")
            result_file = self.evidence_dir / "test-results.json"
            results = {
                "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "target": target,
                "exit_code": code,
                "passed": self.passed,
                "failed": self.failed,
                "selected_markers": selected,
            }
            result_file.write_text(json.dumps(results, indent=2), encoding="utf-8")
            (self.evidence_dir / "security-summary.md").write_text(
                "# FlashTix Part D Run Summary\n\n"
                f"- Generated: {results['generated_at']}\n"
                f"- Target: `{target}`\n"
                f"- Result: **{'PASS' if code == 0 else 'FAIL'}**\n"
                f"- Passed: {self.passed}; failed: {self.failed}\n"
                f"- Selected checks: {', '.join(selected)}\n\n"
                "## Findings\n\n"
                "| Finding | Severity / result | Evidence / recommendation |\n"
                "|---|---|---|\n"
                f"| Automated checks selected in this run | {'FAIL' if code else 'PASS'} | "
                f"See `pytest-report.html` and `live-console.txt`; {self.passed} passed, {self.failed} failed. |\n"
                "| Shared-token cancellation has no per-user ownership check | Medium (Integrity) | "
                "Use server-verified user identity and require booking ownership for cancellation. |\n"
                "| External service exposure from outside the local Compose network | Unverified | "
                "Repeat port and authentication probes from an independent host on each relevant network path. |\n\n"
                "See `pytest-report.html` and `live-console.txt` for per-test output and evidence. "
                "The local Compose check cannot establish reachability from every external network path. "
                "This application uses a shared bearer token and does not implement per-user booking ownership.\n",
                encoding="utf-8",
            )
        self.events.put(("done", (code, str(report), str(self.evidence_dir))))

    def _run_process(self, command: list[str], env: dict[str, str], log, title: str) -> int:
        self.events.put(("line", f"\n> {' '.join(command)}"))
        try:
            process = subprocess.Popen(
                command,
                cwd=ROOT,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
        except OSError as exc:
            self.events.put(("line", f"ERROR: could not start {title}: {exc}"))
            return 127
        assert process.stdout is not None
        active_test: str | None = None
        for line in process.stdout:
            clean = line.rstrip()
            log.write(clean + "\n")
            log.flush()
            self.events.put(("line", clean))
            test_match = re.search(r"(security[\\/][^\s:]+\.py::[A-Za-z0-9_]+)", clean)
            if test_match:
                active_test = test_match.group(1)
                self.events.put(("test", (active_test, "RUNNING")))
            result_match = re.search(r"(?:^|\s)(PASSED|FAILED|SKIPPED)(?:\s|$)", clean)
            if result_match:
                result = result_match.group(1)
                if result == "PASSED":
                    self.passed += 1
                elif result == "FAILED":
                    self.failed += 1
                if active_test:
                    self.events.put(("test", (active_test, result)))
                    self.completed += 1
                    self.events.put(("progress", self.completed))
                active_test = None
        code = process.wait()
        self.events.put(("line", f"{title}: exit code {code}"))
        return code

    def _poll(self) -> None:
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "line":
                    self._write(str(value))
                elif kind == "test":
                    test_name, test_status = value
                    if test_name not in self.test_rows:
                        self.test_rows[test_name] = self.test_results.insert(
                            "", "end", values=(test_name, test_status)
                        )
                    else:
                        self.test_results.item(self.test_rows[test_name], values=(test_name, test_status))
                    self.status.set(f"Running tests: {self.completed}/{self.expected} complete · {test_status}")
                elif kind == "progress":
                    self.progress.configure(value=int(value))
                else:
                    code, report, folder = value
                    self.running = False
                    self.progress.stop()
                    self.run_button.configure(state="normal")
                    self.open_button.configure(state="normal")
                    self.status.set("Finished: PASS" if code == 0 else f"Finished: FAIL (exit {code})")
                    self._write(f"Pytest report: {report}")
                    self._write(f"Evidence folder: {folder}")
        except queue.Empty:
            pass
        self.root.after(100, self._poll)

    def open_evidence(self) -> None:
        if self.evidence_dir and self.evidence_dir.exists():
            os.startfile(self.evidence_dir)  # type: ignore[attr-defined]


def main() -> None:
    root = tk.Tk()
    SecurityTester(root)
    root.mainloop()


if __name__ == "__main__":
    main()
