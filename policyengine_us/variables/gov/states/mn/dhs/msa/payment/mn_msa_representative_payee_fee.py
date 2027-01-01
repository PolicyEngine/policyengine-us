from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dhs.msa.mn_msa_living_arrangement import (
    MNMSALivingArrangement,
    effective_arrangement,
    unsettled_amounts,
)


class mn_msa_representative_payee_fee(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Supplemental Aid representative payee fee allowance"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/2017/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44",
        "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/mndhs-073585.pdf#page=7",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mn.dhs.msa.special_needs
        uses_payee = person("mn_msa_uses_representative_payee", period)
        unsettled = (
            effective_arrangement(person, period) == MNMSALivingArrangement.UNSETTLED
        )
        held = unsettled_amounts(period, parameters).special_needs
        amount = where(
            unsettled,
            held.representative_payee_fee.amount,
            p.representative_payee_fee.amount,
        )
        # Subd. 5(f) applied to the recipient, unlike the unit-wide guardian
        # fee. The 2024 amendment removed this percentage limit.
        fee = p.representative_payee_fee
        if hasattr(fee, "gross_income_rate"):
            gross = person("mn_msa_gross_income", period)
            amount = min_(amount, max_(gross, 0) * fee.gross_income_rate)
        return uses_payee * amount
