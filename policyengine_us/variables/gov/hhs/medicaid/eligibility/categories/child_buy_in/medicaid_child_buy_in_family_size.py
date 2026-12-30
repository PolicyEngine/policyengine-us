from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.child_buy_in._child_budget import (
    family_budget,
)


class medicaid_child_buy_in_family_size(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    label = "Family size for the child disability Medicaid buy-in"
    documentation = (
        "Enter the agency unit when household links do not establish it, "
        "including North Dakota caretaker relatives. Iowa includes linked "
        "spouses and children of either spouse. Supply consecutive monthly "
        "ages for Texas birthdays. Defaults to the "
        "MAGI household in Colorado and the family in North Dakota."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/colorado/10-CCR-2505-10-8.100",
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=16",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2303",
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf#page=35",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-361-111",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/n-6300-eligibility-income-budgeting",
    )

    def formula_2026(person, period, parameters):
        return family_budget(person, period, parameters, count_members=True)
