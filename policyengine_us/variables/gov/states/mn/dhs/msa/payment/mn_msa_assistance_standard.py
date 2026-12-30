from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dhs.msa.mn_msa_living_arrangement import (
    MNMSALivingArrangement,
    effective_arrangement,
    unsettled_amounts,
)


class mn_msa_assistance_standard(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Supplemental Aid assistance standard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256D.44",
        "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/mndhs-073585.pdf#page=4",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mn.dhs.msa.assistance_standard
        unsettled = (
            effective_arrangement(person, period) == MNMSALivingArrangement.UNSETTLED
        )
        held = unsettled_amounts(period, parameters).assistance_standard
        category = person("mn_msa_payment_category", period)
        # Preserve the existing prospective fallback when future household
        # rates are unsettled. The 2026 table has all payment categories.
        if period.start.year > 2026:
            return where(unsettled, held.amount[category], p.amount[category])
        # Only the living-alone fallback uses the held standard. A known
        # facility placement takes precedence over an unsettled arrangement.
        # The held table need not contain the current pre-1994 categories.
        use_held = unsettled & (
            category == MNMSALivingArrangement.INDIVIDUAL_LIVING_ALONE
        )
        return where(use_held, held.amount.INDIVIDUAL_LIVING_ALONE, p.amount[category])
