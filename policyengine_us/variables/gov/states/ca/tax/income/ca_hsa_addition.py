from policyengine_us.model_api import *


class ca_hsa_addition(Variable):
    value_type = float
    entity = TaxUnit
    label = "California HSA addition"
    documentation = (
        "Health Savings Account contributions federally excluded from AGI but "
        "added back for California income tax."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.CA
    reference = "https://www.ftb.ca.gov/forms/2025/2025-1005-publication.pdf#page=10"

    def formula(tax_unit, period, parameters):
        payroll_contributions = add(
            tax_unit, period, ["health_savings_account_payroll_contributions"]
        )
        # California doesn't have either exclusion. It adds back the federal
        # deduction only while there is one.
        deduction = add(
            tax_unit,
            period,
            above_the_line(parameters, period, ["health_savings_account_ald"]),
        )
        return payroll_contributions + deduction
