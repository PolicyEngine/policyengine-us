from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.meets_medically_needy_limits_without_part_b_premium import (
    premium_in_expenses,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.is_federal_medicaid_immigration_status_eligible import (
    yearly_federal_medicaid_immigration_status_eligible,
)
from policyengine_us.variables.gov.hhs.medicaid.income._couple_standard import (
    spouses_split_by_facility,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_countable_amounts,
    msp_spouse_lives_in_facility,
    msp_spouse_value,
    msp_spouses_combine_income,
    msp_spouses_test_separately,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_tier_limits import (
    msp_tier_limits,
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


def only_joint_test_gives_medicaid(person, month, parameters):
    """Whether a spouse who lives apart has other Medicaid only as a couple.

    The model's Medicaid splits a couple only by SSI's facility entries, and for
    the whole year. In other months apart it still adds up both incomes and costs,
    although each spouse counts alone (42 CFR 435.602(a)(2)(iii)). Income in the QI
    band is above the limits for one older or disabled person in the states where
    other Medicaid closes QI. Only medical costs of the person's own can open
    Medicaid then.
    """
    year = month.this_year
    spouse = _ssi_spouse_index(person, year)
    added_up = (
        (spouse >= 0)
        & msp_spouses_test_separately(person, month, spouse)
        & ~spouses_split_by_facility(person, year)
        & person("has_aged_or_disabled_medicaid_besides_msp", year)
    )
    if not added_up.any():
        return added_up
    state = person.household("state_code_str", year)
    p = parameters(year).gov
    limits = p.hhs.medicaid.eligibility.categories.medically_needy.limit.income
    fpg_rate, ssi_rate = limits.fpg_rate[state], limits.ssi_rate[state]
    own_limit = select(
        [fpg_rate > 0, ssi_rate > 0],
        [
            fpg_rate * person("msp_fpg", month),
            ssi_rate * p.ssa.ssi.amount.individual,
        ],
        default=limits.individual[state],
    )
    own_costs = person(
        "medicaid_medically_needy_medical_expenses", year
    ) - premium_in_expenses(person, year)
    own_income = person("msp_countable_income", month) - own_costs / MONTHS_IN_YEAR
    return added_up & (np.round(own_income, 2) > np.round(own_limit, 2))


def medicaid_entered_for_year(person, year):
    """Whether an entry says that the person has Medicaid in this year."""
    entered = person("receives_medicaid", year)
    if has_input_for_period(person.simulation, "medicaid_enrolled", year):
        entered = entered | person("medicaid_enrolled", year)
    return entered


def medicaid_pays_facility_care(person, month):
    """Whether Medicaid pays for a person's care in a facility this month.

    That person has Medicaid, whichever route opened it. The model has no
    route for nursing homes, so no eligibility test above shows it. A resident
    entered as enrolled in Medicaid or as receiving it has it too. A missing
    entry also reads as false, so a false entry says nothing.
    """
    pays = person(
        "ssi_medicaid_pays_majority_of_care", month
    ) | medicaid_entered_for_year(person, month.this_year)
    resident = person("ssi_lives_in_medical_treatment_facility", month)
    return (resident & pays) | person("is_in_medicaid_facility", month)


def medicaid_shown_by_entry(person, month):
    """Whether an entry shows that the person has Medicaid this month."""
    return medicaid_pays_facility_care(person, month) | medicaid_entered_for_year(
        person, month.this_year
    )


def savings_program_covers(person, month):
    """Whether QMB, SLMB or QI covers the person this month.

    Medicaid that pays for care in a facility closes QI, but not the other two.
    """
    any_group = person("msp_income_eligible", month) & person(
        "msp_asset_eligible", month
    )
    return (
        person("is_qmb_eligible", month)
        | person("is_slmb_eligible", month)
        | (any_group & ~medicaid_pays_facility_care(person, month))
    )


def savings_program_covers_couple(person, month, parameters):
    """Whether two Medicare spouses get help when they are tested together."""
    year = month.this_year
    spouse = _ssi_spouse_index(person, year)
    on_medicare = person("is_medicare_eligible", year)
    _, _, income = msp_countable_amounts(person, month, parameters, spouse)
    fpg = parameters(month).gov.hhs.fpg
    group = person.household("state_group_str", month)
    fpg_for_two = fpg.first_person[group] + fpg.additional_person[group]
    qmb, slmb, qi = msp_tier_limits(
        person,
        month,
        parameters,
        test=(income / MONTHS_IN_YEAR, fpg_for_two / MONTHS_IN_YEAR),
    )
    return (
        on_medicare
        & msp_spouse_value(on_medicare, spouse)
        & (qmb | slmb | qi)
        & person("msp_asset_eligible", month)
    )


def state_pays_resident_premium(person, month, parameters):
    """Whether the state pays a resident's Part B premium as part of Medicaid.

    An all-groups state pays it for everybody on Medicaid, whatever the income
    (CMS manual for state payment of Medicare premiums, chapter 1, section
    1.6.3). The list of states starts in 2024 and stands in for earlier years.

    The payment starts in the second month after the first month on Medicaid
    (42 U.S.C. 1395v(h)(2), 42 CFR 407.47(d)(1)): July for care from May. A
    payment that a savings program has started runs on, because it ends only
    when the person leaves all Medicaid groups (42 CFR 407.48(c)). Last year's
    income may not be entered. So last year counts by its Medicaid entries, and
    for a couple by this year's income, tested together as before the move.
    """
    pays = medicaid_pays_facility_care(person, month)
    if not pays.any():
        return pays
    year = month.this_year
    state = person.household("state_code_str", year)
    start = f"{max(month.start.year, 2024)}-01-01"
    buy_in = parameters(start).gov.hhs.medicare.part_b.buy_in
    pays = (
        pays
        & buy_in.covers_all_medicaid_groups[state].astype(bool)
        & person("is_federal_medicaid_immigration_status_eligible", year)
    )
    if not pays.any():
        return pays
    last = month.last_month
    before = last.last_month

    def helped(earlier):
        if earlier.this_year == year:
            return savings_program_covers(person, earlier)
        return savings_program_covers_couple(person, year.first_month, parameters)

    return pays & (
        helped(last)
        | (
            medicaid_shown_by_entry(person, last)
            & (medicaid_shown_by_entry(person, before) | helped(before))
        )
    )


def resident_waits_for_buy_in(person, month, parameters):
    """Whether entries show that the state doesn't pay a resident's premium yet.

    Care since January doesn't show when it began. January and February then
    keep the help that the income gives.
    """
    first_month = month.this_year.first_month
    if month == first_month:
        return person.filled_array(False)
    waits = medicaid_pays_facility_care(person, month) & ~state_pays_resident_premium(
        person, month, parameters
    )
    if month.last_month == first_month:
        waits = waits & ~medicaid_shown_by_entry(person, first_month)
    return waits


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
