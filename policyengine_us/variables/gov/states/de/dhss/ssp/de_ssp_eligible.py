from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    _ssi_monthly_joint_claim,
)


def _de_ssp_before_waiver(person, period, parameters, eligible):
    """State share after countable income, before waiver and rounding."""
    p = parameters(period).gov.states.de.dhss.ssp.amount
    joint_claim = _ssi_monthly_joint_claim(person, period)
    is_couple = joint_claim & (
        _ssi_couple_total(person, period.this_year, eligible.astype(int)) == 2
    )
    per_person_amount = where(is_couple, p.couple / 2, p.individual)
    uncapped_ssi = person("uncapped_ssi", period)
    reduction = max_(0, -uncapped_ssi)
    supplement = max_(0, per_person_amount - reduction)
    # 20 CFR 416.2025(b)(3) applies the higher state rate to
    # the deemed budget, capped at the claimant's own award.
    deeming = person("is_ssi_spousal_deeming_applies_monthly", period)
    federal = person("ssi_amount_if_eligible", period)
    income = person("ssi_countable_income_monthly", period)
    deemed = max_(p.couple, p.individual) - max_(income - federal, 0)
    own = p.individual + min_(0, person("uncapped_ssi_without_spousal_deeming", period))
    supplement = where(deeming, min_(deemed, own), supplement)
    return where(
        is_couple,
        _ssi_couple_total(person, period.this_year, supplement) / 2,
        supplement,
    )


class de_ssp_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Delaware State Supplementary Payment"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = (
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415058",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502005001#d2",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-2025.htm",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/de.html",
    )

    def formula(person, period, parameters):
        is_ssi_eligible = person("is_ssi_eligible", period)
        p = parameters(period).gov.states.de.dhss.ssp
        is_adult = person("age_in_month", period) >= p.minimum_age
        # SI 01415.049 through .058 C.2 pay code A only in federal
        # living arrangement A. A certified address alone is insufficient.
        federal = person("ssi_federal_living_arrangement", period)
        federal_a = federal == federal.possible_values.OWN_HOUSEHOLD
        living_arrangement = person.household("de_ssp_living_arrangement", period)
        in_certified_residential_care_home = (
            living_arrangement
            == living_arrangement.possible_values.CERTIFIED_RESIDENTIAL_CARE_HOME
        )
        candidate = (
            is_ssi_eligible & is_adult & federal_a & in_certified_residential_care_home
        )
        # SI 02005.001 D.2 requires excess income strictly below the
        # state rate. A waiver does not undo financial eligibility.
        amount = _de_ssp_before_waiver(person, period, parameters, candidate)
        return candidate & (amount > 0)
