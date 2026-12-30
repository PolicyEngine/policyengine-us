from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.child_buy_in._child_budget import (
    family_budget,
)


class medicaid_child_buy_in_gross_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Gross countable monthly family income for child Medicaid buy-in"
    unit = USD
    documentation = (
        "Enter verified gross income in North Dakota and the family budget before "
        "the final MBIC exclusion in Texas. Defaults to monthly SSI sources for "
        "the ordinary family. Override for special sources, state exclusions and "
        "unrepresented relationships. Louisiana uses natural or legal parents, "
        "excluding stepparents."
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
        return family_budget(person, period, parameters, count_members=False)
