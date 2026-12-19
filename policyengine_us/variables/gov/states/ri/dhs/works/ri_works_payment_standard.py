from policyengine_us.model_api import *


class ri_works_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Rhode Island Works payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        # PDF pages 31-32
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13277_20250226153243922.pdf#page=31",
        "https://rules.sos.ri.gov/Regulations/part/218-20-00-2",
        "https://dhs.ri.gov/press-releases/rhode-island-works-families-see-increase-benefits-fy-2025-state-budget",
    )
    defined_for = StateCode.RI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ri.dhs.works
        member = spm_unit.members("ri_works_is_assistance_unit_member", period)
        unit_size = spm_unit("spm_unit_size", period) - spm_unit.sum(~member)
        max_table_size = p.payment_standard.max_unit_size
        # The table begins at one person. An empty case has no payment.
        capped_size = clip(unit_size, 1, max_table_size).astype(int)
        base_amount = where(unit_size > 0, p.payment_standard.amount[capped_size], 0)

        # Add additional amount per person beyond max table size
        additional_persons = max_(unit_size - max_table_size, 0)
        additional_amount = additional_persons * p.payment_standard.additional_person

        standard = base_amount + additional_amount

        # Apply subsidized housing reduction
        receives_housing = spm_unit("receives_housing_assistance", period.this_year)
        housing_reduction = where(receives_housing, p.subsidized_housing_reduction, 0)

        return max_(standard - housing_reduction, 0)
