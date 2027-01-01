from policyengine_us.model_api import *


def receives_ssi_in_month(person, month):
    return (person("ssi", month) > 0) | person("receives_ssi", month)


class is_ssi_recipient_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "SSI recipients"
    documentation = (
        "Qualifies for Medicaid due to receiving SSI in Section 1634 and "
        "SSI-criteria states, or due to satisfying a Section 209(b) state's "
        "more restrictive SSI-recipient Medicaid criteria. A month in which "
        "section 1619 status keeps Medicaid also qualifies for the year."
    )
    definition_period = YEAR
    reference = (
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501715010",
        "https://www.law.cornell.edu/uscode/text/42/1396a#f",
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
        # Preserve the annual count of reported months. A positive payment
        # in any month independently establishes modeled receipt.
        reported = add(person, period, ["receives_ssi"]) > 0
        paid = np.logical_or.reduce(
            [person("ssi", month) > 0 for month in period.get_subperiods(MONTH)]
        )
        receives_ssi = reported | paid
        return (
            (receives_ssi & is_covered & covered_classification)
            | person("is_209b_ssi_recipient_for_medicaid", period)
            | any_month(person, period, ["keeps_medicaid_under_section_1619"])
        )
