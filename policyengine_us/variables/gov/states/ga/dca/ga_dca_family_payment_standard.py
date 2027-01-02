from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dca.ga_dca_payment_standard import (
    highest_published_rate,
)


def family_rate(spm_unit, period, parameters):
    household = spm_unit.household
    current = household("ga_dca_payment_standard", period)
    p = parameters(period).gov.states.ga.dca.hcv
    protected = highest_published_rate(
        household, period, parameters, p.decrease_protection_months
    )
    under_contract = spm_unit("receives_housing_assistance", period.this_year)
    # A location missing from the current schedule has no DCA rate to pay.
    return where(under_contract & (current > 0), protected, current)


class ga_dca_family_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "Georgia DCA Housing Choice Voucher payment standard for the family"
    documentation = (
        "The published rate for the family's home. A family that reports housing "
        "assistance is assumed to have held its voucher contract since before any "
        "decrease, so it keeps the higher earlier rate for the protection period. "
        "For a newer contract, enter the family's own rate here, by month or as "
        "the year's total."
    )
    unit = USD
    defined_for = StateCode.GA
    reference = (
        "https://www.law.cornell.edu/cfr/text/24/982.505#c",
        # PDF pages 262-263.
        "https://dca.georgia.gov/document/document/administrative-plan-122026/download#page=262",
    )

    def formula(spm_unit, period, parameters):
        return family_rate(spm_unit, period, parameters)
