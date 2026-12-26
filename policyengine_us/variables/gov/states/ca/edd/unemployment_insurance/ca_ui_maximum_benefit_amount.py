from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class ca_ui_maximum_benefit_amount(Variable):
    """Maximum benefit entitlement under California UIC § 1281(b)-(c).

    The 26-times-weekly-benefit cap limits benefit dollars, not the number
    of weeks when receiving a reduced weekly benefit. The base-period wage
    cap can result in fewer than 26 full weekly benefits.
    """

    value_type = float
    entity = Person
    label = "California UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ca_ui_monetarily_eligible"
    reference = (
        "https://www.leginfo.ca.gov/pub/07-08/bill/asm/ab_0751-0800/ab_798_bill_20071005_chaptered.html",
        "https://edd.ca.gov/siteassets/files/pdf_pub_ctr/de44.pdf#page=90",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.edd.unemployment_insurance.mba
        wba = person("ca_ui_weekly_benefit_amount", period)
        # Whole cents, as the eligibility tests read these wages.
        base_period_cents = whole_cents(person("ca_ui_base_period_wages", period))
        # Section 1281(c) rounds the lesser limit up to the next whole dollar.
        return np.ceil(
            min_(
                p.max_weeks * wba,
                p.base_period_wages_share * base_period_cents / 100,
            )
        )
