from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouse_lives_in_facility,
    msp_spouses_combine_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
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
    """Whether Medicaid pays for a person's care in a facility this month.

    That person has Medicaid, whichever route opened it. The model has no
    route for nursing homes, so no eligibility test above shows it. A resident
    entered as enrolled in Medicaid or as receiving it has it too. A missing
    entry also reads as false, so a false entry says nothing.
    """
    year = month.this_year
    pays = person("ssi_medicaid_pays_majority_of_care", month) | person(
        "receives_medicaid", year
    )
    if has_input_for_period(person.simulation, "medicaid_enrolled", year):
        pays = pays | person("medicaid_enrolled", year)
    resident = person("ssi_lives_in_medical_treatment_facility", month)
    return (resident & pays) | person("is_in_medicaid_facility", month)


def state_pays_resident_premium(person, month, parameters):
    """Whether the state pays a resident's Part B premium as part of Medicaid.

    An all-groups state pays it for everybody on Medicaid, whatever the income
    (CMS manual for state payment of Medicare premiums, chapter 1, section
    1.6.3). The list of states starts in 2024 and stands in for earlier years.
    """
    pays = medicaid_pays_facility_care(person, month)
    if not pays.any():
        return pays
    year = month.this_year
    state = person.household("state_code_str", year)
    start = f"{max(month.start.year, 2024)}-01-01"
    buy_in = parameters(start).gov.hhs.medicare.part_b.buy_in
    return (
        pays
        & buy_in.covers_all_medicaid_groups[state].astype(bool)
        & person("is_federal_medicaid_immigration_status_eligible", year)
    )


def facility_care_closes_qi(person, month):
    """Whether Medicaid that pays for facility care closes QI this month.

    Two Medicare spouses who both live in facilities are still tested together.
    Under 42 CFR 435.602(a)(2)(iii) each counts alone, which puts most of them
    in QMB or SLMB. Closing QI would take that help away, so it stays open.
    """
    spouse = _ssi_spouse_index(person, month.this_year)
    tested_together = msp_spouses_combine_income(
        person, month, spouse
    ) & msp_spouse_lives_in_facility(person, month, spouse)
    return medicaid_pays_facility_care(person, month) & ~tested_together
