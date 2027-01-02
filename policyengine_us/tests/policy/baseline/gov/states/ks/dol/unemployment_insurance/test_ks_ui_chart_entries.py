"""Kansas unemployment claims: a chart's zero is an entry, whoever else enters one."""

# Python, because YAML cases have no charts.
import pytest

from policyengine_us import Simulation


def claims(people, year, axis):
    """Return ks_ui by chart point and person, for separate Kansas households."""
    years = (year - 1, year)
    wages = {
        "ks_ui_high_quarter_wages": 9_600,
        "ks_ui_base_period_wages": 28_800,
        "ks_ui_quarters_with_wages": 3,
    }
    situation = {
        "people": {
            name: {
                "age": {str(y): 40 for y in years},
                **{k: {str(y): v for y in years} for k, v in wages.items()},
                **entries,
            }
            for name, entries in people.items()
        },
        "households": {
            name: {"members": [name], "state_code": {str(y): "KS" for y in years}}
            for name in people
        },
        "axes": [[axis]],
    }
    for entity in ("tax_units", "spm_units", "families", "marital_units"):
        situation[entity] = {name: {"members": [name]} for name in people}
    result = Simulation(situation=situation).calculate("ks_ui", year)
    return result.reshape(axis["count"], len(people)).tolist()


ORDERS = [("chart", "other"), ("other", "chart"), ("chart",)]


@pytest.mark.parametrize("order", ORDERS)
@pytest.mark.parametrize("period", ["2026", 2026])
def test_a_chart_enters_zero_as_last_years_payment(order, period):
    # A June 7, 2026 claim with 17 weeks out of work in 2026 and 16 in 2027. A week pays
    # 4.25% x 9,600 = 408. If the chart says that 2026 paid nothing, 2027 pays 16 x 408 =
    # 6,528. If it says 408, one week is used: 15 x 408 = 6,120. The other claimant
    # enters four paid weeks, 1,632, and asks for ten more: 10 x 408 = 4,080.
    claim = {
        "unemployment_insurance_benefit_year_start_day": {"2026": 158, "2027": -208},
        "ks_ui_gross_weekly_earnings": {"2026": 0, "2027": 0},
    }
    people = {
        "chart": {**claim, "weeks_unemployed": {"2026": 17, "2027": 16}},
        "other": {
            **claim,
            "weeks_unemployed": {"2027": 10},
            "ks_ui": {"2026": 1_632},
        },
    }
    axis = {
        "name": "ks_ui",
        "period": period,
        "index": order.index("chart"),
        "count": 2,
        "min": 0,
        "max": 408,
    }
    expected = {"chart": [6_528, 6_120], "other": [4_080, 4_080]}
    assert claims({name: people[name] for name in order}, 2027, axis) == [
        [expected[name][point] for name in order] for point in range(2)
    ]


@pytest.mark.parametrize("order", ORDERS)
def test_a_chart_enters_zero_as_this_years_weekly_earnings(order):
    # June 1, 2025 claims with ten weeks paid 203 at earnings of 307, 2,030 in all, and
    # ten more weeks in 2026. Six of 16 weeks are left. At zero earnings each pays 408,
    # 2,448 in all. At 307 each pays 408 - (307 - 102) = 203, 1,218 in all.
    claim = {
        "unemployment_insurance_benefit_year_start_day": {"2025": 152, "2026": -214},
        "weeks_unemployed": {"2026": 10},
        "ks_ui_benefits_already_paid_reported": {"2026": 2_030},
    }
    people = {
        "chart": {**claim, "ks_ui_gross_weekly_earnings": {"2025": 307}},
        "other": {**claim, "ks_ui_gross_weekly_earnings": {"2025": 307, "2026": 307}},
    }
    axis = {
        "name": "ks_ui_gross_weekly_earnings",
        "period": "2026",
        "index": order.index("chart"),
        "count": 2,
        "min": 0,
        "max": 307,
    }
    expected = {"chart": [2_448, 1_218], "other": [1_218, 1_218]}
    assert claims({name: people[name] for name in order}, 2026, axis) == [
        [expected[name][point] for name in order] for point in range(2)
    ]
