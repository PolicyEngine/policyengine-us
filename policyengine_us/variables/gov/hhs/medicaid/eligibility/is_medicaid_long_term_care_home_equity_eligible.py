from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_home_equity_eligible import (
    state_home_equity_limit,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.medicaid_home_equity_limit_family_exception import (
    may_have_own_child,
    resident_family_exception,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)

# 42 U.S.C. 1396p(f)(2) and (4). Section 6014(b) of Public Law 109-171 leaves
# out coverage from applications before 2006.
EXEMPTIONS = (
    "medicaid_ltss_home_occupied_by_spouse",
    "medicaid_ltss_home_occupied_by_child_under_21",
    "medicaid_ltss_home_occupied_by_blind_or_disabled_child",
    "medicaid_ltss_home_equity_hardship_waiver",
)


def latest_answer(person, name, month):
    """Each person's latest entry up to this month, or else the stored answer.

    Once one person enters a month, Core stores false for everybody else, and
    their own earlier entry would no longer hold.
    """
    answer = person(name, month)
    known = reported(person, name, month)
    simulation = person.simulation
    entered = simulation.get_holder(name).get_input_periods(simulation.branch_name)
    for earlier in sorted(entered, reverse=True):
        if earlier.start < month.start:
            own = reported(person, name, earlier)
            answer = where(own & ~known, person(name, earlier), answer)
            known = known | own
    return answer


class is_medicaid_long_term_care_home_equity_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid long-term care home equity eligible"
    definition_period = YEAR
    reference = (
        "https://www.congress.gov/bill/119th-congress/house-bill/1/text",
        "https://fhb.hhs.texas.gov/sites/default/files/documents/mepd-26-2.pdf#page=465",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=17",
        "https://www.medicaid.gov/medicaid/spa/downloads/WY-26-0004.pdf",
    )
    documentation = (
        "Annual January snapshot. From 2026 apply the Texas, Delaware and "
        "Wyoming elections to non-agricultural homes. Other states retain "
        "the federal maximum. So does an owner on another person's return who "
        "lives with a possible child if no parent ID or child count is "
        "entered. In every state a spouse or qualifying child "
        "entered as living in the home, a granted hardship waiver and unbroken "
        "coverage since before 2006 lift the limit if they hold in January. "
        "Use the monthly screen for midyear changes."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care
        receives_long_term_care = person(
            "receives_medicaid_long_term_care_services", period
        )
        home_is_agricultural = person("home_is_on_agricultural_land", period)
        family_exception = resident_family_exception(person, period, parameters)
        home_equity = person("home_equity", period)
        limit = p.home_equity.limit
        exempt = np.zeros(person.count, dtype=bool)
        if period.start.year >= 2026 and np.any(receives_long_term_care):
            # FIPS 60, 64 and 68 have no state name. Read FIPS directly
            # unless the household supplied a code or name of its own.
            household = person.household.reference_entity
            named = reported(household, "state_code", period) | reported(
                household, "state_name", period
            )
            fips = person.household("state_fips", period)
            limit = state_home_equity_limit(fips, p, annual=True, by_fips=True)
            if np.any(named):
                state = person.household("state_code", period)
                limit = where(
                    household.project(named),
                    state_home_equity_limit(state, p, annual=True),
                    limit,
                )
            # Nothing entered tells whether the child at home is the owner's,
            # so the exception may hold. Keep the maximum for this owner.
            limit = where(
                may_have_own_child(person, period, parameters),
                p.home_equity.limit,
                limit,
            )
            # A missing month ends uninterrupted coverage. Only January counts.
            exempt = person(
                "medicaid_ltss_grandfathered_pre_2006_home_equity", period.first_month
            )
            for name in EXEMPTIONS:
                exempt = exempt | latest_answer(person, name, period.first_month)
        home_equity_limit = where(
            home_is_agricultural,
            p.home_equity.agricultural_limit,
            limit,
        )
        return (
            ~receives_long_term_care
            | family_exception
            | exempt
            | (home_equity <= home_equity_limit)
        )
