from policyengine_us.model_api import *


class ca_cdcc(Variable):
    value_type = float
    entity = TaxUnit
    label = "California Child and Dependent Care Expenses Credit"
    unit = USD
    reference = "https://www.ftb.ca.gov/forms/2020/2020-3506-instructions.html"
    definition_period = YEAR
    defined_for = StateCode.CA

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ca.tax.income.credits.child_dependent_care
        agi = tax_unit("adjusted_gross_income", period)
        federal_cdcc = add(tax_unit, period, p.input)
        # R&TC 17052.6(b) tiers include their upper limits ("$40,000 or
        # less", "over $40,000 but not over $70,000"), so right=True keeps
        # AGI equal to a threshold in the tier that ends there.
        rate = p.rate.calc(agi, right=True)
        return federal_cdcc * rate
