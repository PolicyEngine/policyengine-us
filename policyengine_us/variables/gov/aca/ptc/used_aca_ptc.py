from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_before_filing_gate_by_month import (
    used_coverage_month_credit,
)


def annual_used_credit(tax_unit, period, parameters):
    # The credit cannot exceed the enrollment premiums of the coverage
    # family (26 CFR 1.36B-3(d)(1)(i)); an enrollee outside the tax family
    # pays their own share of the policy.
    return min_(
        tax_unit("aca_ptc", period)
        * tax_unit("marketplace_share_of_year_outside_family_medicaid", period),
        max_(0, tax_unit("aca_ptc_coverage_family_premium", period)),
    )


class used_aca_ptc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Used ACA premium tax credit for Marketplace months"
    documentation = (
        "Matching part-year family Medicaid counts reduce the credit to the remaining months. "
        "California from 2027 sums monthly credits capped by the family's "
        "premium. A negative price means missing and permits an estimate. "
        "Zero is a free month. Stored non-enrollment excludes estimated "
        "prices but allows supplied premiums. Elsewhere the annual cap "
        "treats a missing premium as zero and the credit "
        "this is the lesser of aca_ptc and the coverage family's selected "
        "Marketplace plan premium (aca_ptc_coverage_family_premium), modeling "
        "the enrollment-premium cap in 26 CFR 1.36B-3(d)(1). The calculated "
        "selected premium is zero without modeled Marketplace enrollment. "
        "A supplied enrollment premium can still apply. Household net income "
        "and household tax count this credit through premium_tax_credit_in_force. "
        "Sum used_aca_ptc across tax units for total credits received and "
        "their federal cost."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-26/section-1.36B-3#p-1.36B-3(d)(1)"

    def formula(tax_unit, period, parameters):
        return annual_used_credit(tax_unit, period, parameters)

    def formula_2027(tax_unit, period, parameters):
        return used_coverage_month_credit(
            tax_unit, period, parameters, annual_used_credit
        )
