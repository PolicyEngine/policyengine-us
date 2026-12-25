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


def _ongoing_home_couple(person, period, spouse_index, both_eligible):
    # MS 2400 C: both spouses must continue in the same living arrangement.
    category = person("ky_ssp_category", period)
    categories = category.possible_values
    home = (
        (category == categories.PCH)
        | (category == categories.FCH)
        | (category == categories.CIS)
    )
    same_home = both_eligible & home & (category == category[spouse_index])
    if not np.any(same_home):
        return same_home

    previous = period.offset(-1)
    unchanged = person("ky_ssp_category", previous) == category
    continuing = same_home & unchanged & unchanged[spouse_index]
    if not np.any(continuing):
        return continuing

    # A positive joint deficit was necessary and sufficient for a qualifying
    # pair last month, regardless of how that deficit was allocated.
    claim = person("ky_ssp_claim_type", previous)
    prior_pair = claim == claim.possible_values.COUPLE_BOTH_ELIGIBLE
    prior, _ = _ky_ssp_budget(person, previous)
    return continuing & prior_pair & (np.round(prior + prior[spouse_index], 2) > 0)


class ky_ssp_payment_shortfall(Variable):
    value_type = float
    entity = Person
    label = "Kentucky SSP standard less countable income and federal SSI"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLV.pdf#page=52",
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

        # MS 2400 C: after the first month, revert to pooling if either
        # spouse would lose eligibility on an individual budget.
        ongoing = _ongoing_home_couple(person, period, spouse_index, both_eligible)
        individual = np.round(individual_shortfall, 2)
        positive = individual > 0
        separate = ongoing & positive & positive[spouse_index]

        # §9(2): split the joint shortfall in other two-recipient cases.
        # The one-care standard already covers the couple. Deduct the spouse's
        # income and assign the entire shortfall to the spouse receiving care.
        # Compare at cent precision before dividing a joint deficit.
        return select(
            [both_eligible & ~separate, one_care],
            [
                np.round(individual_shortfall + individual_shortfall[spouse_index], 2)
                / 2,
                np.round(individual_shortfall - income[spouse_index], 2),
            ],
            default=individual,
        )
