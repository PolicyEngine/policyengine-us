from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._federal_ssi_payment import (
    has_federally_administered_supplement,
)


class is_ssi_recipient_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "SSI recipients"
    documentation = (
        "Qualifies for Medicaid due to receiving SSI in Section 1634 and "
        "SSI-criteria states, or due to satisfying a Section 209(b) state's "
        "more restrictive SSI-recipient Medicaid criteria."
    )
    definition_period = YEAR
    reference = (
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501715010",
        "https://secure.ssa.gov/poms.nsf/lnx/0501730005#a2",
        "https://www.medicaid.gov/resources-for-states/downloads/macpro-ig-more-restrictive-requirements-1902f-209bstates.pdf#page=3",
    )

    def formula(person, period, parameters):
        state = person.household("state_code_str", period)
        categories = parameters(period).gov.hhs.medicaid.eligibility.categories
        is_covered = categories.ssi_recipient.is_covered[state].astype(bool)
        classified = person("medicaid_ssi_recipient_state_classification", period)
        classifications = classified.possible_values
        covered_classification = (classified == classifications.SECTION_1634) | (
            classified == classifications.SSI_CRITERIA
        )
        receives_ssi = (person("ssi", period) > 0) | (
            add(person, period, ["receives_ssi"]) > 0
        )
        # SSA counts either a federal SSI payment or a federally administered
        # supplement in at least one month for Section 1634 determinations.
        candidates = is_covered & (classified == classifications.SECTION_1634)
        for month in period.get_subperiods(MONTH):
            remaining = candidates & ~receives_ssi
            if not np.any(remaining):
                break
            receives_ssi = receives_ssi | has_federally_administered_supplement(
                person, month, parameters, remaining
            )
        return (receives_ssi & is_covered & covered_classification) | person(
            "is_209b_ssi_recipient_for_medicaid", period
        )
