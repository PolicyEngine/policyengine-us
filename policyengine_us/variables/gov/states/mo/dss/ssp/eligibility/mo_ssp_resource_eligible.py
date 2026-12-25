from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._spouses import (
    state_couple_total,
    state_is_married,
)


class mo_ssp_resource_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Missouri SSP resource eligible"
    definition_period = MONTH
    defined_for = StateCode.MO
    reference = (
        "https://dssmanuals.mo.gov/supplemental-aid-to-the-blind/0405-000-00/0405-050-00/",
        "https://dssmanuals.mo.gov/december-1973-eligibility-requirements/1035-000-00/1035-005-00/",
        "https://dssmanuals.mo.gov/wp-content/uploads/2022/07/mhabd-appendix-j.pdf#page=2",
        "https://dssmanuals.mo.gov/wp-content/uploads/2022/07/mhabd-appendix-j.pdf#page=4",
        "https://dssmanuals.mo.gov/wp-content/uploads/2018/10/appendix_k.pdf#page=3",
        "https://dssmanuals.mo.gov/wp-content/uploads/2018/10/appendix_k.pdf#page=5",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/mo.html",
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.010",
    )

    def formula(person, period, parameters):
        living_arrangement = person("mo_ssp_living_arrangement", period)
        categories = living_arrangement.possible_values
        is_sab = living_arrangement == categories.SAB
        is_snc = (living_arrangement != categories.SAB) & (
            living_arrangement != categories.NONE
        )

        p = parameters(period).gov.states.mo.dss.ssp.eligibility.resource_limit
        individual_limit = where(is_sab, p.sab.individual, p.snc.individual)
        couple_limit = where(is_sab, p.sab.couple, p.snc.couple)
        return ~(is_sab | is_snc) | meets_mo_ssp_resource_limit(
            person, period, individual_limit, couple_limit
        )


def meets_mo_ssp_resource_limit(person, period, individual_limit, couple_limit):
    # The couple limit applies to property of either spouse when the
    # claimant is married and living with the spouse (§ 1035.005.00).
    # RSMo 208.010.1 also treats spouses separated to obtain medical or
    # nursing care as living together, retaining the declared marriage.
    personal_resources = person("ssi_countable_resources", period.this_year)
    married = state_is_married(person, period.this_year)
    countable_resources = where(
        married,
        state_couple_total(person, period.this_year, personal_resources),
        personal_resources,
    )
    # RSMo 208.010.2(7) allows resources "not to exceed" the limit.
    resources = np.round(countable_resources.astype(np.float64), 2)
    return resources <= where(married, couple_limit, individual_limit)
