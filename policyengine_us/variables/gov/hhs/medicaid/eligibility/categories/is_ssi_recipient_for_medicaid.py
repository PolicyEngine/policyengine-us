from policyengine_us.model_api import *


class is_ssi_recipient_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "SSI recipients"
    documentation = (
        "Qualifies for Medicaid due to receiving SSI in Section 1634 and "
        "SSI-criteria states, or due to satisfying a Section 209(b) state's "
        "more restrictive SSI-recipient Medicaid criteria. Section 1619 "
        "status qualifies when its months (medicaid_section_1619_months), "
        "with any reported family Medicaid months, fill the year."
    )
    definition_period = YEAR
    reference = (
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501715010",
        "https://www.law.cornell.edu/uscode/text/42/1396a#f",
        "https://uscode.house.gov/us/usc/t42/s1382h/#b",
        "https://www.ecfr.gov/current/title-42/section-435.120#p-435.120(c)",
        "https://www.ecfr.gov/current/title-42/section-435.121#p-435.121(b)",
        "https://secure.ssa.gov/poms.nsf/lnx/0502302010",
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
        # Section 1619 status covers its own months. It gives the yearly
        # category when, with any reported family months, they fill the year.
        # Fewer months count through medicaid_part_year_coverage_fraction.
        section_1619_all_year = (person("medicaid_section_1619_months", period) > 0) & (
            person("medicaid_part_year_coverage_fraction", period) == 1
        )
        return (
            (receives_ssi & is_covered & covered_classification)
            | section_1619_all_year
            | person("is_209b_ssi_recipient_for_medicaid", period)
        )
