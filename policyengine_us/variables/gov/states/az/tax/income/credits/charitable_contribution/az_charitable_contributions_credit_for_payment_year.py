from policyengine_us.model_api import *


class az_charitable_contributions_credit_for_payment_year(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Arizona charitable contribution credit attributable to gifts paid this year"
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AZ
    reference = "https://www.azleg.gov/ars/43/01088.htm"

    def formula(tax_unit, period):
        credit = tax_unit("az_charitable_contributions_credit_potential", period)
        late_payment = "az_charitable_credit_contributions_paid_after_year_end"
        paid_next_year = max_(tax_unit(late_payment, period), 0)
        credited_last_year = max_(tax_unit(late_payment, period.last_year), 0)
        return max_(credit - paid_next_year, 0) + credited_last_year
