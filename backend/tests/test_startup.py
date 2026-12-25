import subprocess
import sys


def test_starting_the_app_loads_no_ai_sdk() -> None:
    # Together they are most of the modules the app would load, and every test run, manage.py
    # command and server start would wait for them. Import them where a call is made.
    code = (
        "import sys, django; django.setup(); import config.urls;"
        "print('loaded:', *sorted({'anthropic', 'openai'} & set(sys.modules)))"
    )
    done = subprocess.run(  # noqa: S603  # fixed arguments
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert done.stdout.splitlines()[-1].split() == ["loaded:"]
