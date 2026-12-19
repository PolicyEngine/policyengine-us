from policyengine_us.model_api import *


class is_ssi_recipient_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "SSI recipients"
    documentation = (
        "Qualifies for Medicaid due to receiving SSI in Section 1634 and "
        "SSI-criteria states, or due to satisfying a Section 209(b) state's "
        "more restrictive SSI-recipient Medicaid criteria. Also includes "
        "Pennsylvania residents who receive only a State Supplementary Payment."
    )
    definition_period = YEAR
    reference = (
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501715010",
        "https://www.law.cornell.edu/uscode/text/42/1396a#f",
        "https://www.medicaid.gov/resources-for-states/downloads/macpro-ig-more-restrictive-requirements-1902f-209bstates.pdf#page=3",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dhs/documents/docs/publications/documents/2023-medicaid-state-plan/0010%20Attach.%202.2A.pdf#page=21",
    )

    def formula(person, period, parameters):
        state = person.household("state_code_str", period)
        gov = parameters(period).gov
        categories = gov.hhs.medicaid.eligibility.categories
        is_covered = categories.ssi_recipient.is_covered[state].astype(bool)
        classified = person("medicaid_ssi_recipient_state_classification", period)
        classifications = classified.possible_values
        covered_classification = (classified == classifications.SECTION_1634) | (
            classified == classifications.SSI_CRITERIA
        )
        receives_ssi = (person("ssi", period) > 0) | (
            add(person, period, ["receives_ssi"]) > 0
        )
        receives_pa_ssp_only = False
        if gov.states.pa.dhs.ssp.medicaid_covers_ssp_only:
            receives_pa_ssp_only = (
                (state == "PA") & ~receives_ssi & (add(person, period, ["pa_ssp"]) > 0)
            )
        return (
            (receives_ssi & is_covered & covered_classification)
            | receives_pa_ssp_only
            | person("is_209b_ssi_recipient_for_medicaid", period)
        )
