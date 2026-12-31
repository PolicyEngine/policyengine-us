"""Wages entered by month don't stop the SNAP work exemption before 2015."""

from policyengine_core.reforms import Reform

from policyengine_us import Simulation


def test_monthly_wages_in_2014_keep_the_yearly_average():
    wages = {f"2014-{month:02d}": 1_000 if month < 7 else 0 for month in range(1, 13)}
    unit = {"unit": {"members": ["worker"]}}
    simulation = Simulation(
        situation={
            "people": {
                "worker": {
                    "age": {"2014": 35},
                    "weekly_hours_worked_before_lsr": {"2014": 15},
                    "weeks_worked": {"2014": 26},
                    "employment_income": {"2014": 6_000},
                    "monthly_employment_income": wages,
                }
            },
            "tax_units": unit,
            "spm_units": unit,
            "households": {
                "unit": {"members": ["worker"], "state_code": {"2014": "KS"}}
            },
        },
        # The model's rule starts in 2015. Supply 7 CFR 273.7(b)(1)(vii)'s 30 hours.
        reform=Reform.from_dict(
            {
                "gov.usda.snap.work_requirements.general.weekly_hours_threshold": {
                    "2014-01-01.2014-12-31": 30
                }
            },
            country_id="us",
        ),
    )
    # 6,000 / 52 = 115.38 is below 7.25 x 30 = 217.50, and 15 x 26 / 52 = 7.5 hours.
    exempt = "is_snap_work_registration_exempt_employed"
    assert not simulation.calculate(exempt, "2014-01")[0]
    assert not simulation.calculate(exempt, "2014-07")[0]
