from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.ky.dcbs.ssp.ky_ssp_countable_income import (
    _ky_ssp_countable_earnings,
    _ky_ssp_first_month,
    _ky_ssp_homes,
    _ky_ssp_own_budget,
)
from policyengine_us.variables.gov.states.ky.dcbs.ssp.ky_ssp_payment_standard import (
    _ky_ssp_one_care_recipient,
)

# Amounts are stored in single precision, so a budget that comes to exactly the
# standard can miss it by one storage step (about $0.0001 at $1,610). Income one
# cent a year below the standard leaves $0.0008 a month, or half that per spouse.
STORAGE_STEPS = 1


def _shortfall(standard, income):
    shortfall = standard - income
    tolerance = STORAGE_STEPS * np.spacing(np.float32(standard))
    return where(np.abs(shortfall) <= tolerance, 0, shortfall)


def _ky_ssp_deducted_ssi(person, period, parameters, apart):
    """Federal SSI to deduct. For spouses who live apart, it is at least the
    benefit for one person on their own income.

    Under 20 CFR 416.1801(c), an eligible spouse "was living in the same household"
    on the first day of the month. The model's SSI also treats spouses in one
    household entry as a couple when one of them lives in a care home.
    """
    ssi = person("ssi", period).astype(float)
    p = parameters(period).gov.ssa.ssi
    given = monthly_input(person, period, "ssi")
    entered = has_input_for_period(person.simulation, "ssi", period)
    abolished = p.abolish_ssi or (given is not None and not entered)
    if abolished or not np.any(apart):
        return ssi
    earned = max_(
        person("ssi_earned_income", period)
        - person("ssi_blind_or_disabled_working_student_exclusion_monthly", period),
        0,
    )
    unearned = (
        person("ssi_unearned_income", period)
        + person("ssi_unearned_income_deemed_from_ineligible_parent_monthly", period)
        + person("ssi_in_kind_support_and_maintenance_monthly", period) / 2
    )
    rate = ssi_living_arrangement_amount(
        person, period, parameters, p.amount.individual
    )
    alone = rate - _apply_ssi_exclusions_monthly(earned, unearned, parameters, period)
    receives = person("is_ssi_eligible", period) & person(
        "takes_up_ssi_if_eligible", period.this_year
    )
    # An entered amount stands. A zero may be no entry, because an entry for one
    # person gives everyone else in the run zero
    # (https://github.com/PolicyEngine/policyengine-core/issues/810).
    stands = entered & (ssi > 0)
    return where(apart & receives & ~stands, max_(ssi, alone), ssi)


class ky_ssp_payment_shortfall(Variable):
    value_type = float
    entity = Person
    label = "Kentucky SSP standard less countable income and federal SSI"
    documentation = (
        "The standard less the person's own budget. Two spouses who both "
        "receive caretaker services split their combined shortfall. Spouses "
        "in care homes or community integration keep separate budgets, "
        "unless they share an arrangement and one would be ineligible alone. "
        "In the first month, each counts half of the couple's income."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/921/002/015/",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLV.pdf#page=51",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLV.pdf#page=52",
        "https://www.ecfr.gov/current/title-20/section-416.1801#p-416.1801(c)",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ky.pdf#page=1",
    )

    def formula(person, period, parameters):
        standard = person("ky_ssp_payment_standard", period).astype(float)
        income = person("ky_ssp_countable_income", period).astype(float)

        spouse = _ssi_spouse_index(person, period.this_year)
        spouse_index = np.maximum(spouse, 0)
        category = person("ky_ssp_category", period)
        same_arrangement = category == category[spouse_index]
        first_month = _ky_ssp_first_month(person, period)
        half = first_month & person("ssi_couple_computation_applies", period)
        # Spouses in different arrangements live apart if one is in a home. SSI
        # still counts them as a couple in the month they separate (20 CFR
        # 416.1830(a)).
        home = _ky_ssp_homes(category)
        separating = half & home & ~same_arrangement
        apart = (
            (half | _ky_ssp_own_budget(person, period))
            & ~same_arrangement
            & (home | home[spouse_index])
            & ~(separating | separating[spouse_index])
        )
        ssi = _ky_ssp_deducted_ssi(person, period, parameters, apart)
        # MS 2400 C.2, D.1 and G.1 also count half of the couple's SSI.
        income += where(half, (ssi + ssi[spouse_index]) / 2, ssi)

        claim_type = person("ky_ssp_claim_type", period)
        both_eligible = (
            claim_type == claim_type.possible_values.COUPLE_BOTH_ELIGIBLE
        ) & (spouse >= 0)
        one_care = _ky_ssp_one_care_recipient(person, period, spouse)
        couple_income = income + income[spouse_index]
        own_shortfall = _shortfall(standard, income)

        # §9(2): combine the standards and income of two eligible spouses and
        # split the shortfall. MS 2400 A does this for two caretaker spouses.
        # MS 2400 C and D treat spouses in a PCH, an FCH or CIS as individuals.
        # Under §8(7) and MS 2400 C.5, two in the same arrangement combine their
        # income if either would be ineligible as an individual.
        caretaker = category == category.possible_values.CARETAKER
        one_ineligible = min_(own_shortfall, own_shortfall[spouse_index]) <= 0
        combined = (
            both_eligible
            & same_arrangement
            & (caretaker | first_month | one_ineligible)
        )

        # A budget "as a couple" (MS 2400 C.5) deducts $65 from the couple's
        # earnings once, but each spouse's own countable income deducts it.
        earnings = max_(
            person("ssi_earned_income", period)
            - person("ssi_blind_or_disabled_working_student_exclusion", period),
            0,
        ).astype(float)
        separate_earnings = _ky_ssp_countable_earnings(earnings, period, parameters)
        joint_earnings = _ky_ssp_countable_earnings(
            earnings + earnings[spouse_index], period, parameters
        )
        second_exclusion = where(
            caretaker | half,
            0,
            joint_earnings - separate_earnings - separate_earnings[spouse_index],
        )
        joint_income = couple_income + second_exclusion

        # The one-care standard already covers the couple. Deduct the spouse's
        # income and assign the entire shortfall to the spouse receiving care.
        return select(
            [combined, one_care],
            [
                _shortfall(standard + standard[spouse_index], joint_income) / 2,
                _shortfall(standard, couple_income),
            ],
            default=own_shortfall,
        )
