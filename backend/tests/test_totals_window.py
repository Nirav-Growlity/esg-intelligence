"""Period windows (dashboard.md C1 and C7, intensity.md C2)."""

import pytest

from ghg.totals.window import Window, fy_label, fy_start, month_index


def test_a_window_holds_both_ends_and_nothing_outside() -> None:
    # C1's worked example: FY 2025-26 is 24303 to 24314.
    fy = Window(2025, 4, 2026, 3)

    assert month_index(2025, 4) == 24303
    assert month_index(2026, 3) == 24314
    assert fy.contains(2025, 4)
    assert fy.contains(2026, 3)
    assert fy.contains(2025, 12)
    assert not fy.contains(2025, 3)
    assert not fy.contains(2026, 4)


def test_a_window_loads_every_calendar_year_it_touches() -> None:
    assert list(Window(2024, 11, 2026, 2).years) == [2024, 2025, 2026]
    assert list(Window.calendar_year(2025).years) == [2025]


def test_april_to_march_is_the_only_financial_year_test() -> None:
    assert Window.financial_year(2025).is_april_to_march
    # A two-year timeframe from April to March counts too: the model looks at months only.
    assert Window(2023, 4, 2025, 3).is_april_to_march
    assert not Window(2025, 4, 2026, 2).is_april_to_march
    assert not Window.calendar_year(2025).is_april_to_march


@pytest.mark.parametrize(
    ("view", "baseline"),
    [
        # C7: FY 2025-26 with baseline 2023 compares 2023-04 to 2024-03.
        (Window.financial_year(2025), Window(2023, 4, 2024, 3)),
        # A CY view compares the whole baseline calendar year.
        (Window.calendar_year(2025), Window(2023, 1, 2023, 12)),
        # So does a Custom range, whatever its months.
        (Window(2025, 2, 2025, 7), Window(2023, 1, 2023, 12)),
    ],
)
def test_the_baseline_window_follows_the_view(view: Window, baseline: Window) -> None:
    assert view.baseline(2023) == baseline


def test_financial_years_start_in_april_and_carry_the_start_year() -> None:
    assert fy_start(2025, 4) == 2025
    assert fy_start(2026, 3) == 2025
    assert fy_start(2026, 1) == 2025
    assert fy_label(2025) == "FY 2025-26"
    assert fy_label(1999) == "FY 1999-00"
    assert Window.financial_year(2025) == Window(2025, 4, 2026, 3)


def test_intensitys_financial_year_option_carries_the_end_year() -> None:
    # The option labelled "2025-26" has value 2026 (intensity.md C2).
    assert Window.measurement(2026, financial=True) == Window(2025, 4, 2026, 3)
    assert Window.measurement(2026, financial=False) == Window(2026, 1, 2026, 12)
