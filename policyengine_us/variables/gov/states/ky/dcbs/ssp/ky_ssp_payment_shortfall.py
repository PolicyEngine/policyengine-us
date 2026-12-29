from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.ky.dcbs.ssp.ky_ssp_payment_standard import (
    _ky_ssp_one_care_recipient,
)

# Amounts are stored in single precision, so a budget that comes to exactly the
# standard can miss it by a few storage steps (about $0.0001 each at $1,610).
STORAGE_STEPS = 4


def _shortfall(standard, income):
    shortfall = standard - income
    tolerance = STORAGE_STEPS * np.spacing(np.float32(standard))
    return where(np.abs(shortfall) <= tolerance, 0, shortfall)


class ky_ssp_payment_shortfall(Variable):
    value_type = float
    entity = Person
    label = "Kentucky SSP standard less countable income and federal SSI"
    documentation = (
        "The standard less the person's own budget. For a couple who are both "
        "eligible, each spouse gets half of the couple's combined shortfall in "
        "every month. The separate budgets of a couple who stay in the same "
        "home after the first month are not modeled."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/921/002/015/",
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

        # §9(2): combine the standards and income of two eligible spouses and
        # split the shortfall. The one-care standard already covers the couple.
        # Deduct the spouse's income and assign the entire shortfall to the
        # spouse receiving care.
        return select(
            [both_eligible, one_care],
            [
                _shortfall(standard + standard[spouse_index], couple_income) / 2,
                _shortfall(standard, couple_income),
            ],
            default=_shortfall(standard, income),
        )
