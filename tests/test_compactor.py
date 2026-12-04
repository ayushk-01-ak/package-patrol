"""Unit tests for agents/compactor.py."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from agents.compactor import compact_build_log, is_repeated_error


def test_compacts_demo_app_import_error():
    sample_log = """
    Collecting textutils==2.0.0
    Downloading textutils-2.0.0-py3-none-any.whl
    Requirement already satisfied: pytest in /usr/lib/python
    ========================= ERRORS =========================
    ERROR collecting demo/demo_app/tests/test_app.py
    demo/demo_app/app.py:3: in <module>
        from textutils import clean_text
    E   ImportError: cannot import name 'clean_text' from 'textutils' (C:\\proj\\textutils\\__init__.py)
    """
    result = compact_build_log(sample_log)

    assert result["status"] == "ok"
    assert result["error_type"] == "ImportError"
    assert "clean_text" in result["error_message"]
    assert result["primary_location"] == "demo/demo_app/app.py:3"
    assert {"name": "textutils", "version": "2.0.0"} in result["packages_detected"]
    assert "Downloading textutils" not in result["compact_text"]
    assert result["error_signature"].startswith("err_")


def test_handles_empty_or_missing_log():
    result_none = compact_build_log(None)
    result_blank = compact_build_log("   \n\t  ")

    assert result_none["status"] == "empty_log"
    assert result_none["error_type"] == "EmptyLog"
    assert result_blank["status"] == "empty_log"


def test_handles_extremely_long_log_within_max_chars(tmp_path):
    noisy_lines = ["Downloading chunk_data_package.whl ..."] * 500
    noisy_lines.append("demo/demo_app/app.py:3: in <module>")
    noisy_lines.append("E   ModuleNotFoundError: No module named 'textutils'")
    huge_log = "\n".join(noisy_lines)

    audit_file = tmp_path / "raw_build.log"
    result = compact_build_log(huge_log, max_chars=500, save_raw_to=audit_file)

    assert len(result["compact_text"]) <= 500
    assert result["error_type"] == "ModuleNotFoundError"
    assert audit_file.exists()
    assert len(audit_file.read_text(encoding="utf-8")) == len(huge_log)


def test_same_error_on_windows_and_linux_gives_same_signature():
    win_log = (
        "C:\\Users\\soumy\\package-patrol\\demo\\demo_app\\app.py:3: in <module>\n"
        "E   ImportError: cannot import name 'clean_text' from 'textutils' (C:\\venv\\textutils\\__init__.py)"
    )
    linux_log = (
        "/sandbox/run_992/demo/demo_app/app.py:3: in <module>\n"
        "E   ImportError: cannot import name 'clean_text' from 'textutils' (/opt/venv/textutils/__init__.py)"
    )
    res_win = compact_build_log(win_log)
    res_linux = compact_build_log(linux_log)

    assert res_win["error_signature"] == res_linux["error_signature"]
    assert is_repeated_error(res_linux["error_signature"], [res_win["error_signature"]]) is True


def test_different_errors_give_different_signatures():
    log_a = "E   ImportError: cannot import name 'clean_text' from 'textutils'"
    log_b = "E   AssertionError: assert 'hello' == 'world'"

    sig_a = compact_build_log(log_a)["error_signature"]
    sig_b = compact_build_log(log_b)["error_signature"]

    assert sig_a != sig_b
    assert is_repeated_error(sig_b, [sig_a]) is False