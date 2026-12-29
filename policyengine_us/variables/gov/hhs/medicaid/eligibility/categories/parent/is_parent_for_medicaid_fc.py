from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_household_income import (
    annual_income_in_cents,
    calculated_medicaid_household_income,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    _entered,
    medicaid_income_eligible,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.ga.dch.medicaid.ga_medicaid_parent_income_limit import (
    ga_parent_annual_limits,
)


class is_parent_for_medicaid_fc(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid parent financial criteria"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/cfr/text/42/435.110"

    def formula(person, period, parameters):
        income_limit = person("medicaid_parent_income_limit", period)
        eligible = medicaid_income_eligible(person, period, parameters, income_limit)
        ga = parameters(period.stop).gov.states.ga.dch.medicaid.parent
        if not ga.in_effect or not ga.income_limit.use_published_disregard:
            return eligible
        in_ga = person.household("state_code", period) == StateCode.GA
        if not in_ga.any():
            return eligible

        size = person("medicaid_household_size", period)
        guideline = fpg(
            size, person.household("state_group_str", period), period, parameters
        )
        parent = parameters(period).gov.hhs.medicaid.eligibility.categories.parent
        _, published, minimum = ga_parent_annual_limits(
            ga.income_limit, size, guideline, parent.fpl_disregard
        )
        # Match the applied standard at its stored precision. Higher groups
        # use the base alone and one-person groups have no parent standard.
        corrected = (
            in_ga
            & (minimum > published)
            & (income_limit == (minimum / guideline).astype(income_limit.dtype))
        )
        if not corrected.any():
            return eligible

        # Restore only the annual shortfall. Rounding the monthly standard
        # up to another whole dollar would extend eligibility too far.
        entered = _entered(person, "medicaid_income_level", period)
        if entered is not None:
            level = person("medicaid_income_level", period)
            eligible = where(corrected & entered, level <= income_limit, eligible)
            corrected = corrected & ~entered
        supplied = _entered(person, "medicaid_household_income", period)
        if supplied is not None:
            stored = person("medicaid_household_income", period)
            cents = annual_income_in_cents(stored, period)
            eligible = where(corrected & supplied, cents <= minimum * 100, eligible)
            corrected = corrected & ~supplied
        if corrected.any():
            # The uncast household calculation restores each member's cents
            # before summing in double precision under the usual MAGI rules.
            dollars = calculated_medicaid_household_income(person, period)
            eligible = where(corrected, dollars <= minimum, eligible)
        return eligible
