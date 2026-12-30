from policyengine_us.model_api import *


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
        return eligible & person(
            "is_federal_medicaid_immigration_status_eligible", period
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


def medicaid_pays_facility_care(person, month):
    """Whether a person has Medicaid in a care facility this month.

    That person has Medicaid, whichever route opened it. The model has no
    route for nursing homes, so no eligibility test above shows it. Three
    entries can: Medicaid pays most of the care, the facility is funded by
    Medicaid, or somebody entered Medicaid enrollment for a resident.
    """
    in_facility = person("ssi_lives_in_medical_treatment_facility", month)
    has_medicaid = (
        in_facility & person("ssi_medicaid_pays_majority_of_care", month)
    ) | person("is_in_medicaid_facility", month)
    year = month.this_year
    # Only an entry counts: calculating enrollment here would loop through
    # medical expenses back to the Part B premium. Somebody without an entry
    # reads as false and keeps the result of the other entries.
    if has_input_for_period(person.simulation, "medicaid_enrolled", year):
        has_medicaid = has_medicaid | (in_facility & person("medicaid_enrolled", year))
    return has_medicaid


def facility_care_closes_qi(person, month, parameters):
    """Whether that Medicaid closes the QI group this month.

    Illinois stays as it is while its premium coverage is unsettled
    (state_limit_covers_qi_band).
    """
    income = parameters(month).gov.hhs.medicare.savings_programs.eligibility.income
    state = person.household("state_code_str", month)
    unsettled = income.state_limit_covers_qi_band[state].astype(bool)
    return medicaid_pays_facility_care(person, month) & ~unsettled
