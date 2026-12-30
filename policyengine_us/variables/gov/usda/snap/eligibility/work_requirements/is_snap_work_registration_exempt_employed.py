from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_counts_pay_by_month import (
    entered_pay,
)


class is_snap_work_registration_exempt_employed(Variable):
    value_type = bool
    entity = Person
    label = "Exempt from SNAP work registration by working 30 hours weekly or earning the equivalent"
    definition_period = MONTH
    documentation = (
        "Whether the person is exempt from SNAP work registration as an "
        "employed or self-employed person working at least 30 hours weekly "
        "or earning weekly at least the federal minimum wage under 29 U.S.C. "
        "206(a)(1) times 30 hours (7 U.S.C. 2015(d)(2)(E); 7 CFR "
        "273.7(b)(1)(vii)). The exemption also removes the person from the "
        "ABAWD time limit (7 U.S.C. 2015(o)(3)(D)). The yearly average of "
        "weekly hours or earnings can exempt a worker in every month. "
        "Where SNAP counts wages in the months received, a month's own "
        "wages and self-employment income can also exempt the worker in "
        "that month. SNAP converts monthly farm profit to weekly earnings "
        "by multiplying by 12 / 52. In months with farm profit and a full "
        "year of monthly wage entries, the same conversion applies to wages "
        "and other self-employment income in place of the yearly average. "
        "Known limitations: averaging misclassifies people near the 30-hour "
        "threshold, and a part-year worker whose annual earnings reach the "
        "minimum wage x 30 hours x 52 weeks is exempt in every month."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2015/#d-2",
        "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(b)(1)(vii)",
        "https://www.law.cornell.edu/cfr/text/7/273.24",
        "https://uscode.house.gov/us/usc/t29/s206/#a-1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.usda.snap.work_requirements.general
        year = period.this_year
        weekly_hours = person("snap_work_requirement_weekly_hours", year)
        non_farm = person("snap_work_requirement_weekly_earnings", year)
        # Farm profit can be entered by the month, so a farm that starts later in the
        # year exempts nobody before then. Beside it, wages that are entered for every
        # month don't exempt anybody before they rise.
        farm = person("snap_counted_farm_profit", period).astype(np.float64)
        wages_entered = entered_pay(person, year, "monthly_employment_income")
        by_month = (farm > 0) & wages_entered
        sources = [
            "monthly_employment_income",
            "snap_gross_self_employment_income_person",
        ]
        month = add(person, period, sources) * MONTHS_IN_YEAR / WEEKS_IN_YEAR
        non_farm = where(by_month, month, non_farm)
        weekly_earnings = non_farm + farm * MONTHS_IN_YEAR / WEEKS_IN_YEAR
        # Where SNAP counts wages in the months received, the month's own pay
        # exempts too. The year's average still exempts as it did before.
        paid = wages_entered & person.spm_unit("snap_counts_pay_by_month", year)
        own_month = month + farm * MONTHS_IN_YEAR / WEEKS_IN_YEAR
        weekly_earnings = where(paid, max_(weekly_earnings, own_month), weekly_earnings)
        # 7 U.S.C. 2015(d)(2)(E) uses the same thirty hours in both prongs.
        earnings_threshold = (
            parameters(period).gov.dol.minimum_wage * p.weekly_hours_threshold
        )
        # A cent a year is $0.0002 a week. Stored amounts can be a hair off.
        return (weekly_hours >= p.weekly_hours_threshold) | (
            np.round(weekly_earnings - earnings_threshold, 4) >= 0
        )
