from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.ala.ga._case import (
    case_stands,
    case_total,
    counted_cases,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class ca_ala_general_assistance_case_income(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Alameda County General Assistance countable income of the person's case"
    definition_period = MONTH
    defined_for = "in_ala"
    reference = (
        # GA Regulations 9-4-1.1: the income of both spouses or partners.
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=27",
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=29",
    )

    def formula(person, period, parameters):
        income = case_total(
            person,
            period,
            person("ca_ala_general_assistance_countable_income_person", period),
        )
        name = "ca_ala_general_assistance_countable_income"
        unit = person.spm_unit.reference_entity
        entered = unit.project(reported(unit, name, period))
        if not np.any(entered):
            return income
        amount = unit.project(unit(name, period))
        # The members' own incomes stand if the entry is what the unit's formula
        # adds up from them.
        own = person.spm_unit.sum(counted_cases(person, period, income) * income)
        entered = entered & (np.abs(own - amount) >= 0.005)
        # Keep known case income and share only the excess in proportion
        # to the maximums. A lower reported total still replaces the estimate.
        maximum = person("ca_ala_general_assistance_case_maximum", period)
        total = unit.project(unit.sum(case_stands(person, period) * maximum))
        keep = amount > own
        remainder = where(keep, amount - own, amount)
        share = where(keep, income, 0) + remainder * maximum / max_(total, 1)
        return where(entered, share, income)
