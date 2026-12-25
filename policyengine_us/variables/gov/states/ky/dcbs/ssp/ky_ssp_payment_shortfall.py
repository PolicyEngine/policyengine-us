from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.ky.dcbs.ssp.ky_ssp_payment_standard import (
    _ky_ssp_one_care_recipient,
)


def _ky_ssp_budget(person, period):
    standard = person("ky_ssp_payment_standard", period)
    income = person("ky_ssp_countable_income", period).astype(float)
    income += person("ssi", period)
    return standard - income, income


class ky_ssp_payment_shortfall(Variable):
    value_type = float
    entity = Person
    label = "Kentucky SSP standard less countable income and federal SSI"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/921/002/015/",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ky.pdf#page=1",
    )

    def formula(person, period, parameters):
        individual_shortfall, income = _ky_ssp_budget(person, period)

        spouse = _ssi_spouse_index(person, period.this_year)
        spouse_index = np.maximum(spouse, 0)
        claim_type = person("ky_ssp_claim_type", period)
        both_eligible = (
            claim_type == claim_type.possible_values.COUPLE_BOTH_ELIGIBLE
        ) & (spouse >= 0)
        one_care = _ky_ssp_one_care_recipient(person, period, spouse)

        # §9(2): pool both spouses' standards and income before splitting.
        # The one-care standard already covers the couple. Deduct the spouse's
        # income and assign the entire shortfall to the spouse receiving care.
        # Compare at cent precision before dividing a joint deficit.
        return select(
            [both_eligible, one_care],
            [
                np.round(individual_shortfall + individual_shortfall[spouse_index], 2)
                / 2,
                np.round(individual_shortfall - income[spouse_index], 2),
            ],
            default=np.round(individual_shortfall, 2),
        )
