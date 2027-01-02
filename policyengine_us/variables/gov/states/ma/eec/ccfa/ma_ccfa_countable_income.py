from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.ma.eec.ccfa.ma_ccfa_countable_income_person import (
    applying_parents,
    own_incomes,
)


def net_income(spm_unit, period, parameters):
    p = parameters(period).gov.states.ma.eec.ccfa.income.countable_income
    person = spm_unit.members
    income = spm_unit.sum(own_incomes(person, period, parameters))
    parent = applying_parents(person, period)
    deductions = add(person, period, p.deductions)
    return max_(income - spm_unit.sum(parent * deductions), 0)


def own_countable_income(spm_unit, period, parameters):
    """The month's net income, calculated for families that entered none.

    Once one family enters an amount, Core stores a zero for every other family.
    """
    name = "ma_ccfa_countable_income"
    income = spm_unit(name, period)
    entered = reported(spm_unit, name, period)
    if np.any(entered) and not np.all(entered):
        calculated = net_income(spm_unit, period, parameters)
        income = where(entered, income, calculated.astype(income.dtype))
    return income


class ma_ccfa_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts Child Care Financial Assistance (CCFA) countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/eecs-financial-assistance-policy-guide-february-1-2022/download#page=39",
        "https://www.mass.gov/doc/eec-ccfa-2026-04-income-eligible-consolidated-policies-may-6-2026/download#page=22",
    )

    def formula(spm_unit, period, parameters):
        return net_income(spm_unit, period, parameters)
