from policyengine_us.model_api import *


class pa_ui_weekly_benefit_amount(Variable):
    """Pennsylvania weekly benefit rate under 43 P.S. § 804(a)-(b)."""

    value_type = float
    entity = Person
    label = "Pennsylvania UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=132",
        "https://www.pacodeandbulletin.gov/Display/pabull?file=/secure/pabulletin/data/vol56/56-3/88.html",
        "https://www.pa.gov/agencies/dli/resources/for-claimants-workers/benefits-information/benefit-guide.html",
        "https://www.pacodeandbulletin.gov/Display/pacode?file=/secure/pacode/data/034/chapter65/s65.115.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dli.unemployment_insurance
        high_quarter = np.floor(
            max_(person("pa_ui_high_quarter_wages", period), 0) + 0.5
        )
        line = max_(
            np.floor((high_quarter - p.wba.first_high_quarter) / p.wba.bracket), 0
        )
        raw_rate = p.wba.min_amount + line
        # The 2026 table repeats $98 and every $49 thereafter through $588.
        repeats = max_(
            np.floor((raw_rate - p.wba.repeat_offset) / p.wba.repeat_interval), 0
        )
        table_rate = min_(raw_rate - repeats, p.wba.max_amount)
        table_rate = where(high_quarter >= p.wba.first_high_quarter, table_rate, 0)
        wage_rate = np.floor(
            max_(person("pa_ui_full_time_weekly_wage", period), 0)
            * p.wba.full_time_wage_rate
        )
        initial_rate = max_(table_rate, wage_rate)
        # § 404(a)(2)-(3): revert to the table rate if the wage-derived rate
        # cannot qualify, then permit the next two lower table rates.
        base_wages = max_(person("pa_ui_base_period_wages", period), 0)
        qualifying = np.ceil(
            (
                p.wba.first_high_quarter
                + p.wba.bracket * max_(initial_rate - p.wba.min_amount, 0)
                + p.wba.bracket
                - 1
            )
            / p.eligibility.qualifying_wage_share
        )
        selected = where(base_wages >= qualifying, initial_rate, table_rate)
        table_qualifying = np.ceil(
            (high_quarter // p.wba.bracket * p.wba.bracket + p.wba.bracket - 1)
            / p.eligibility.qualifying_wage_share
        )
        shortfall = np.ceil(
            max_(table_qualifying - base_wages, 0)
            * p.eligibility.qualifying_wage_share
            / p.wba.bracket
        )
        selected = where(
            (selected == table_rate) & (shortfall <= 2),
            max_(table_rate - shortfall, 0),
            selected,
        )
        return where(selected >= p.wba.min_amount, min_(selected, p.wba.max_amount), 0)
