from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.ky.dcbs.ssp.ky_ssp_countable_income import (
    _ky_ssp_countable_earnings,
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


class ky_ssp_payment_shortfall(Variable):
    value_type = float
    entity = Person
    label = "Kentucky SSP standard less countable income and federal SSI"
    documentation = (
        "The standard less the person's own budget. Two spouses who both "
        "receive caretaker services split their combined shortfall. Spouses "
        "in care homes or community integration keep separate budgets, "
        "unless they share an arrangement and one would be ineligible alone. "
        "The combined budget of their first month is not modeled."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/921/002/015/",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLV.pdf#page=51",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLV.pdf#page=52",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ky.pdf#page=1",
    )

    def formula(person, period, parameters):
        standard = person("ky_ssp_payment_standard", period).astype(float)
        income = person("ky_ssp_countable_income", period).astype(float)
        income += person("ssi", period)

        spouse = _ssi_spouse_index(person, period.this_year)
        spouse_index = np.maximum(spouse, 0)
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
        category = person("ky_ssp_category", period)
        caretaker = category == category.possible_values.CARETAKER
        same_arrangement = category == category[spouse_index]
        one_ineligible = min_(own_shortfall, own_shortfall[spouse_index]) <= 0
        combined = both_eligible & same_arrangement & (caretaker | one_ineligible)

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
            caretaker,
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
