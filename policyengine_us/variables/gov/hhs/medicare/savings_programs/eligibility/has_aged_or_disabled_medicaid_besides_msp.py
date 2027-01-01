from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.is_federal_medicaid_immigration_status_eligible import (
    yearly_federal_medicaid_immigration_status_eligible,
)


class has_aged_or_disabled_medicaid_besides_msp(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Eligible for aged or disabled Medicaid outside Medicare Savings Programs"
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#a_10_E_iv",
        "https://www.cms.gov/files/document/chapter-1-program-overview-and-policy.pdf#page=37",
    )
    documentation = """
    Reading medicaid_category or is_medicaid_eligible here would loop through
    tax and medical expense calculations back to the Part B premium. Test
    the aged, blind and disabled routes directly, before assigning priority.
    Parent, child, pregnancy, young adult and former foster youth routes keep
    their existing premium treatment. CMS manual section 1.6.3 excludes
    section 1115 demonstrations from the all-groups buy-in.
    SSI pays by month, so annual SSI eligibility would overpay. Worker
    programs can lead through child care subsidies back to this premium.
    Exclude the standard premium itself from spenddown because Medicaid
    cannot reimburse expenses used to meet it (42 CFR 435.831(i)(5)).
    """

    def formula(person, period, parameters):
        covered = parameters(period).gov.hhs.medicaid.eligibility.categories.covered
        eligible = person("is_pa_ssp_only_for_medicaid", period)
        if "is_optional_senior_or_disabled_for_medicaid" in covered:
            eligible = eligible | person(
                "is_optional_senior_or_disabled_for_medicaid", period
            )
        if "is_medically_needy_for_medicaid" in covered:
            eligible = eligible | person(
                "meets_medically_needy_limits_without_part_b_premium", period
            )
        return eligible & yearly_federal_medicaid_immigration_status_eligible(
            person, period, parameters
        )


def other_medicaid_buy_in(person, period, all_groups):
    """Return state payment eligibility and the other-Medicaid QI exclusion."""
    eligible = person("has_aged_or_disabled_medicaid_besides_msp", period)
    take_up = person("takes_up_medicaid_if_eligible", period)
    if not has_input_for_period(person.simulation, "medicaid_enrolled", period):
        return eligible & all_groups & take_up, eligible
    enrolled = person("medicaid_enrolled", period)
    # A missing entry also reads as false. Preserve federal coverage when
    # this happens in an all-group state unless take-up was declined.
    exclude_qi = eligible & (~all_groups | enrolled | ~take_up)
    return eligible & all_groups & enrolled, exclude_qi
