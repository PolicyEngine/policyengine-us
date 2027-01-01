from policyengine_us.model_api import *
from policyengine_us.tools.general import round_to_cents
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_age_reached,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.is_ssi_qualified_noncitizen import (
    ssi_qualified_noncitizen,
)
from policyengine_us.variables.gov.usda.snap.eligibility.waiting_period.is_snap_alien_military_connected import (
    military_connected,
)


def own_or_worked_out(person, name, year, worked_out):
    """The stored value, or the worked-out one where only another home enters it.

    Core stores zero or false for everybody who leaves out such an entry.
    """
    own = reported(person, name, year)
    return where(own | ~own.any(), person(name, year), worked_out)


class sc_ssi_state_supplement_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "South Carolina SSI State Supplement eligible"
    reference = (
        "https://www.law.cornell.edu/regulations/south-carolina/R-126-920",
        "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=29",
        "https://img1.scdhhs.gov/mppm/SCMPPM/Chapter_403.docx",
        "https://img1.scdhhs.gov/mppm/SCMPPM/Chapter_402.docx",
        "https://www.ecfr.gov/current/title-20/section-416.1205",
        "https://www.ecfr.gov/current/title-20/section-416.202",
        "https://uscode.house.gov/us/usc/t8/s1612/#a-2-C",
        "https://uscode.house.gov/us/usc/t22/s7105/#b-1-A",
        "https://secure.ssa.gov/poms.nsf/lnx/0500502111",
        "https://www.scdhhs.gov/communications/social-security-and-supplemental-security-income-cost-living-adjustment-increases-0",
    )
    defined_for = StateCode.SC

    def formula(person, period, parameters):
        # Per S.C. Code Regs. 126-920: aged/blind/disabled + CRCF + income < NIL
        is_aged_blind_disabled = person(
            "is_ssi_aged_blind_disabled", period.this_year
        ) & ssi_age_reached(person, period, parameters)
        in_facility = person("is_in_residential_care_facility", period)
        p = parameters(period).gov.states.sc.scdhhs.ssi_state_supplement
        nil = p.net_income_limit
        countable_income = person("sc_ssi_state_supplement_countable_income", period)
        ssi = person("ssi", period)
        receives_ssi = (ssi > 0) | person("receives_ssi", period)
        year = period.this_year
        status = person("immigration_status", year)
        statuses = status.possible_values
        own_answer = reported(person, "is_ssi_qualified_noncitizen", year)
        qualified = own_or_worked_out(
            person,
            "is_ssi_qualified_noncitizen",
            year,
            ssi_qualified_noncitizen(person, year, parameters),
        )
        # SSI accepts trafficking victims like refugees (22 U.S.C. 7105(b)(1)(A))
        # and asks no quarters of permanent residents who served, or of their
        # families (8 U.S.C. 1612(a)(2)(C)). A resident's own answer comes first.
        accepted = (status == statuses.T_STATUS_OR_PRIMA_FACIE_APPLICATION) | (
            (status == statuses.LEGAL_PERMANENT_RESIDENT)
            & military_connected(person, year, parameters)
        )
        immigration_eligible = (
            (status == statuses.CITIZEN) | qualified | (accepted & ~own_answer)
        )
        # Manual 403.06 exempts SSI recipients from resource checks. Count
        # only the resident's resources: 402.07 excludes a spouse living
        # elsewhere and 126-920(B) treats two resident spouses individually.
        p_resources = parameters(period).gov.ssa.ssi.eligibility.resources
        resources = own_or_worked_out(
            person,
            "ssi_countable_resources",
            year,
            add(person, year, p_resources.countable),
        )
        resource_eligible = round_to_cents(resources) <= p_resources.limit.individual
        income_eligible = (countable_income + ssi) < nil
        # 126-920(A)(6): the home has a participation agreement with the state.
        has_agreement = person("sc_ssi_state_supplement_facility_has_agreement", period)
        return (
            is_aged_blind_disabled
            & in_facility
            & has_agreement
            & income_eligible
            & (receives_ssi | (immigration_eligible & resource_eligible))
        )
