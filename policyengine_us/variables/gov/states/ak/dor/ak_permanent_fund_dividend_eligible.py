from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


def _has_eligible_immigration_status(person, period, eligible_statuses):
    immigration_status = person("immigration_status", period)
    return np.isin(immigration_status.decode_to_str(), eligible_statuses)


class ak_permanent_fund_dividend_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Alaska Permanent Fund Dividend eligible"
    documentation = (
        "Requires an Alaska state code and eligible immigration status in the "
        "dividend year. From 2026, supplied residence and immigration status "
        "from the prior calendar year can also disqualify a person. A child "
        "with a supplied birth year after that qualifying year is ineligible. "
        "With no qualifying-year input array, the dividend-year tests apply. "
        "Use takes_up_ak_permanent_fund_dividend_if_eligible to model "
        "requirements such as applying, residence on the application date "
        "and throughout the qualifying year, 72 consecutive hours of presence "
        "in the prior two years, allowable absences, Selective Service "
        "compliance, a felony sentence or conviction-based incarceration "
        "during the qualifying year, and an eligible parent for a child "
        "born during the qualifying year (AS 43.23.005(c)). "
        "See docs/validation/alaska-pfd.md."
    )
    definition_period = YEAR
    reference = (
        "https://www.akleg.gov/basis/statutes.asp#43.23.005",
        "https://pfd.alaska.gov/eligibility/eligibility-requirements",
        "https://pfd.alaska.gov/eligibility/immigration",
        "https://pfd.alaska.gov/application/applying-for-a-child",
    )
    defined_for = StateCode.AK

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dor
        return _has_eligible_immigration_status(
            person, period, p.permanent_fund_dividend_eligible_immigration_statuses
        )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.ak.dor
        eligible_statuses = p.permanent_fund_dividend_eligible_immigration_statuses
        eligible = _has_eligible_immigration_status(person, period, eligible_statuses)
        qualifying_year = period.last_year
        simulation = person.simulation

        if any(
            has_input_for_period(simulation, variable, qualifying_year)
            for variable in ("state_code_str", "state_code", "state_name", "state_fips")
        ):
            eligible &= (
                person.household("state_code_str", qualifying_year) == StateCode.AK.name
            )

        if any(
            has_input_for_period(simulation, variable, qualifying_year)
            for variable in ("immigration_status", "immigration_status_str")
        ):
            eligible &= _has_eligible_immigration_status(
                person, qualifying_year, eligible_statuses
            )

        if has_input_for_period(simulation, "birth_year", period):
            # Age alone may place a child in either calendar year.
            eligible &= person("birth_year", period) <= qualifying_year.start.year

        return eligible
