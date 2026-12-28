from policyengine_us.model_api import *


class is_medically_needy_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Medically needy"
    documentation = (
        "First-pass Medicaid medically needy/spenddown eligibility. This "
        "models aged, blind, and disabled people in states with a medically "
        "needy pathway for their category; applies state income and asset "
        "limits; and subtracts modeled medical expenses from countable income. "
        "It does not model non-ABD medically needy groups, state budget-period "
        "timing, anticipated-expense rules, or state-specific spenddown "
        "administration beyond the annual expense proxy."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-C/part-435/subpart-D",
        "https://www.ecfr.gov/current/title-42/section-435.602#p-435.602(a)(2)(i)",
        "https://www.ecfr.gov/current/title-42/section-435.831#p-435.831(d)",
        "https://www.ecfr.gov/current/title-42/section-435.845#p-435.845(a)",
        "https://www.ecfr.gov/current/title-20/section-416.1202#p-416.1202(b)",
        # Virginia M0530.300-301, PDF pages 83-85.
        "https://www.dmas.virginia.gov/media/mghpujpo/m05-1-1-26.pdf#page=83",
    )

    def formula(person, period, parameters):
        meets_limits = person("meets_medicaid_medically_needy_limits", period)
        ma = parameters(period).gov.hhs.medicaid
        other_categories = [
            category
            for category in ma.eligibility.categories.covered
            if category
            not in (
                "is_medically_needy_for_medicaid",
                "is_transitional_for_medicaid",
            )
        ]
        not_in_other_pathway = add(person, period, other_categories) == 0
        return meets_limits & not_in_other_pathway
