from policyengine_core.periods import instant
from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.sd.dss.tanf.income.sd_tanf_countable_earned_income_person import (
    countable_earned_income,
)
from policyengine_us.variables.gov.states.sd.dss.tanf.income.sd_tanf_countable_income import (
    income_after_support_paid,
)
from policyengine_us.variables.gov.states.sd.dss.tanf.income.sd_tanf_countable_unearned_income import (
    countable_unearned_income,
    income_of_members_and_parents,
)


def entered_or(population, name, period, amount):
    # Once one home enters a variable, Core stores zeros for every other home.
    entered = population(name, period).astype(np.float64)
    return where(reported(population, name, period), entered, amount)


def payment_income(spm_unit, period, parameters):
    """Countable income from each home's own entries, $0 included.

    Whatever a home doesn't enter is worked out from its income sources.
    """
    person = spm_unit.members
    sources = parameters(period).gov.hhs.tanf.cash.income.sources
    earned = add(person, period, sources.earned)
    earned = entered_or(person, "tanf_gross_earned_income", period, earned)
    earned = countable_earned_income(person, period, parameters, earned)
    earned = entered_or(
        person, "sd_tanf_countable_earned_income_person", period, earned
    )
    earned = income_of_members_and_parents(spm_unit, period, earned)
    earned = entered_or(spm_unit, "sd_tanf_countable_earned_income", period, earned)

    unearned = add(person, period, sources.unearned)
    unearned = entered_or(person, "tanf_gross_unearned_income", period, unearned)
    unearned = countable_unearned_income(spm_unit, period, unearned)
    unearned = entered_or(
        spm_unit, "sd_tanf_countable_unearned_income", period, unearned
    )
    income = income_after_support_paid(spm_unit, period, earned + unearned)
    return entered_or(spm_unit, "sd_tanf_countable_income", period, income)


class sd_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Dakota Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = "https://sdlegislature.gov/Rules/Administrative/67:10:05:02"
    defined_for = "sd_tanf_eligible"

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("sd_tanf_payment_standard", period)
        countable_income = spm_unit("sd_tanf_countable_income", period)
        benefit = max_(payment_standard - countable_income, 0)
        return min_(benefit, payment_standard)

    def formula_2009_12_21(spm_unit, period, parameters):
        standard = spm_unit("sd_tanf_payment_standard", period).astype(np.float64)
        income = spm_unit("sd_tanf_countable_income", period)
        # Before the federal income lists begin, only an entered total is available.
        if period.start >= instant("2010-07-01"):
            income = payment_income(spm_unit, period, parameters)
        p = parameters(period).gov.states.sd.dss.tanf.payment_standard
        # Stored amounts can miss a cent by a hair, so round to cents once here.
        grant = np.round(min_(max_(standard - income, 0), standard), 2)
        return where(grant >= p.minimum_payment, np.floor(grant), 0)
