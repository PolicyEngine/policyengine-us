from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_abd_status,
    ssi_age_reached,
)
from policyengine_us.variables.gov.ssa.ssi._ssi_state_supplement import (
    supplement_medicaid_enrolled,
)


def _rcap_base_eligible(person, period, parameters):
    # SSA 2011: "adult Medicaid or SSI recipients who, because of
    # age, blindness, or disability, are unable to reside in their
    # own home and need care in a residential facility."
    # Indiana RCAP page: "at least 65 years of age, or blind or disabled."
    is_abd = ssi_abd_status(person, period.this_year) & ssi_age_reached(
        person, period, parameters
    )
    receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
    age = person("age", period.this_year)
    p = parameters(period).gov.states["in"].fssa.ssp
    age_eligible = age >= p.age_threshold
    living_arrangement = person("in_ssp_living_arrangement", period)
    arrangements = living_arrangement.possible_values
    in_residential = (living_arrangement == arrangements.LICENSED_RESIDENTIAL) | (
        living_arrangement == arrangements.UNLICENSED_RESIDENTIAL
    )
    candidate = is_abd & age_eligible & in_residential
    return (candidate & receives_ssi) | supplement_medicaid_enrolled(
        person, period, candidate & ~receives_ssi, "IN"
    )


class in_ssp_rcap_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Indiana Residential Care Assistance Program"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = (
        "https://iga.in.gov/laws/2025/ic/titles/12/#12-10-6-2.1",
        "https://www.in.gov/fssa/resource-guide/#Residential_Care_Assistance_Program",
        "https://www.law.cornell.edu/regulations/indiana/455-IAC-1-4-3",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-3-14",
        "https://secure.ssa.gov/poms.nsf/lnx/0501401001CHI",
        "https://www.in.gov/fssa/ddars/files/RCAP-Provider-Guide.pdf#page=10",
    )

    def formula(person, period, parameters):
        return _rcap_base_eligible(person, period, parameters)

    def formula_2014_06_01(person, period, parameters):
        otherwise_eligible = _rcap_base_eligible(person, period, parameters)
        p = parameters(period)
        rcap = p.gov.states["in"].fssa.ssp.rcap
        year = period.this_year

        excess = person("in_ssp_rcap_excess_income", period)
        continuing = person("in_ssp_rcap_continuing", period)
        pays_excess = person("in_ssp_rcap_pays_excess", period)
        income_eligible = (excess == 0) | (continuing & pays_excess)

        # 405 IAC 2-3-14(c)(2) adds the spouse and sets the higher limit "if
        # the couple is living together". A spouse at home or in another kind
        # of facility doesn't live with the resident.
        spouse_index = _ssi_spouse_index(person, year)
        spouse = np.maximum(spouse_index, 0)
        arrangement = person("in_ssp_living_arrangement", period)
        arrangements = arrangement.possible_values
        licensed = arrangement == arrangements.LICENSED_RESIDENTIAL
        county_home = arrangement == arrangements.UNLICENSED_RESIDENTIAL
        lives_with_spouse = (spouse_index >= 0) & (
            (licensed & licensed[spouse]) | (county_home & county_home[spouse])
        )
        own_resources = person("in_ssp_rcap_countable_resources", period).astype(float)
        resources = own_resources + where(lives_with_spouse, own_resources[spouse], 0)
        resource_limit = where(
            lives_with_spouse,
            rcap.resource_limit.with_spouse,
            rcap.resource_limit.individual,
        )
        # IC 12-10-6-2.1(d) and 405 IAC 2-3-14(c) allow the maximum.
        reserves = np.round(resources, 2)
        resource_eligible = reserves <= resource_limit

        return otherwise_eligible & income_eligible & resource_eligible
