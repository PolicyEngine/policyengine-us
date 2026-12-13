from policyengine_us.model_api import *


class pa_ui_max_weeks(Variable):
    """Credit weeks counted toward the maximum benefit amount under Pennsylvania Unemployment Compensation Law § 404(c) (43 P.S. § 804(c)).

    Section 404(c) multiplies the weekly benefit rate by "the number of credit
    weeks during his base year, up to a maximum of twenty-six (26)". This
    count is also the maximum benefit amount divided by the weekly benefit
    rate, which limits the number of dependents' allowance payments
    (§ 404(e)(3)) and the number of full weeks paid. It does not limit
    partial weeks, which draw less from the account (see pa_ui).
    """

    value_type = int
    entity = Person
    label = "Pennsylvania UI maximum weeks"
    unit = "week"
    definition_period = YEAR
    defined_for = "pa_ui_monetarily_eligible"
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=133",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=159",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dli.unemployment_insurance.duration
        return min_(person("pa_ui_credit_weeks", period), p.max_weeks)
