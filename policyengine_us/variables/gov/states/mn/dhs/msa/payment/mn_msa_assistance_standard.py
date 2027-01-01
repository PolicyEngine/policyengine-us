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
        # A known Medicaid placement has its own standard even if another
        # person entered an arrangement. Keep the prospective fallback
        # in unsettled_amounts for years after the last published schedules.
        if period.start.year < 2024:
            unsettled = unsettled & (
                category != MNMSALivingArrangement.MEDICAID_FACILITY
            )
        # The held 2011 table lacks the protected couple rates. Index each
        # table only for people whose standard comes from that table.
        standard = np.empty(category.shape)
        if np.any(unsettled):
            standard[unsettled] = held.amount[category[unsettled]]
        settled = ~unsettled
        if np.any(settled):
            standard[settled] = p.amount[category[settled]]
        return standard
