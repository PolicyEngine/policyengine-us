from policyengine_us.model_api import *


class pa_ui_maximum_benefit_amount(Variable):
    """Compensation account under Pennsylvania Unemployment Compensation Law § 404(c) (43 P.S. § 804(c)).

    The weekly benefit rate times credit weeks, up to 26. Section
    404(e)(4)(ii) reduces the account balance each paid week "by his weekly
    benefit amount without regard to the reduction", so each week charges
    pa_ui_weekly_compensation, before the solvency reduction. The dependents'
    allowance is paid in addition and does not draw on the account.
    """

    value_type = float
    entity = Person
    label = "Pennsylvania UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "pa_ui_monetarily_eligible"
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=133",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=160",
    )

    def formula(person, period, parameters):
        return person("pa_ui_weekly_benefit_amount", period) * person(
            "pa_ui_max_weeks", period
        )
