from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class pa_ui_weekly_compensation(Variable):
    """Compensation for one representative claimed week under Pennsylvania Unemployment Compensation Law § 404(d) (43 P.S. § 804(d)), before the dependents' allowance and the solvency reduction.

    The partial benefit credit is 30% of the weekly benefit rate or $6,
    whichever is greater, raised to the next whole dollar (§ 4(m.3)).
    Earnings above the credit come off the weekly benefit rate, and the
    result is rounded down to a whole dollar (§ 404(d)(1)(i), (d)(3)); L&I
    rounds earnings up to the next dollar, which gives the same amount. A
    week with earnings of at least the rate plus the credit is not a week of
    unemployment (§ 4(u)) and pays nothing. Section 404(e)(4)(ii) charges
    this amount against the compensation account "without regard to the
    reduction".
    """

    value_type = float
    entity = Person
    label = "Pennsylvania UI weekly compensation before the solvency reduction"
    unit = USD
    definition_period = YEAR
    defined_for = "pa_ui_monetarily_eligible"
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=34",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=36",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=133",
        "https://www.pa.gov/agencies/dli/resources/for-claimants-workers/benefits-information/using-the-uc-system/claimant-faqs/reduced-work-hours-faqs.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dli.unemployment_insurance.partial
        rate = person("pa_ui_weekly_benefit_amount", period).astype(int)
        credit_share = int(round(p.credit_rate * 10_000))
        credit = max_(-(-rate * credit_share // 10_000), p.minimum_credit)
        earnings_cents = whole_cents(
            max_(person("pa_ui_gross_weekly_earnings", period), 0)
        ).astype(int)
        unemployed = earnings_cents < (rate + credit) * 100
        excess = max_(-(-earnings_cents // 100) - credit, 0)
        return where(unemployed, max_(rate - excess, 0), 0)
