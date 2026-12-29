from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_engaged_in_sga import (
    earnings_exceed_ssi_sga,
)


class is_ssi_recipient_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "SSI recipients"
    documentation = (
        "Qualifies for Medicaid due to receiving SSI in Section 1634 and "
        "SSI-criteria states, or due to satisfying a Section 209(b) state's "
        "more restrictive SSI-recipient Medicaid criteria. Section 1619(b) "
        "status counts as receiving SSI. In a Section 209(b) state, a person "
        "in section 1619(a) or 1619(b) status also qualifies when reported "
        "eligible for Medicaid in the month before first qualifying under "
        "section 1619."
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
        # Section 1619 status is read month by month, so status in any month
        # counts. A yearly read of a monthly yes/no input returns December
        # alone.
        # Section 1619(a) requires continuing disability-based eligibility.
        # Age or blindness alone neither establishes nor cancels it. The SSI
        # earnings screen uses annual average monthly earnings as a proxy.
        section_1619a = (
            person("meets_ssi_disability_criteria", period)
            & person("ssi_section_1619a_continuing_recipient", period)
            & earnings_exceed_ssi_sga(person, period, parameters)
        )
        section_1619b = np.zeros(person.count, dtype=bool)
        continued = np.zeros(person.count, dtype=bool)
        for month in period.get_subperiods(MONTH):
            in_section_1619b = person(
                "medicaid_ltss_has_section_1619b_ssi_status", month
            )
            section_1619b = section_1619b | in_section_1619b
            paid = (person("ssi", month) > 0) | person("receives_ssi", month)
            in_section_1619 = in_section_1619b | (paid & section_1619a)
            continued = continued | (
                in_section_1619
                & person("was_medicaid_eligible_before_section_1619", month)
            )
        # 42 U.S.C. 1382h(b)(1) and 42 CFR 435.120(c): a person in section
        # 1619(b) status is considered to be receiving SSI for Medicaid.
        ssi_state_covered = (
            (receives_ssi | section_1619b) & is_covered & covered_classification
        )
        # 42 U.S.C. 1382h(b)(3) and 42 CFR 435.121(b)(1) and (b)(3): a
        # Section 209(b) state keeps covering a person in section 1619(a) or
        # 1619(b) status who was eligible for Medicaid in the month before
        # first qualifying under section 1619, even if they fail the state's
        # own criteria.
        section_209b_continued = (
            classified == classifications.SECTION_209B
        ) & continued
        return (
            ssi_state_covered
            | section_209b_continued
            | person("is_209b_ssi_recipient_for_medicaid", period)
        )
