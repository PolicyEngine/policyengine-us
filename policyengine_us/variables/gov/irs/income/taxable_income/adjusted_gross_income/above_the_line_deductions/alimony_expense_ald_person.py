from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.alimony_agreement_adopts_repeal import (
    alimony_under_old_rules,
)


class alimony_expense_ald_person(Variable):
    value_type = float
    entity = Person
    label = "Alimony expense ALD for each person"
    unit = USD
    documentation = (
        "The alimony each person pays under a divorce or separation instrument "
        "executed before 2019 unless a later modification adopts the repeal. "
        "alimony_expense_ald adds the head's and spouse's amounts for the tax "
        "unit's return."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/215",
        "https://www.irs.gov/taxtopics/tc452",
    )

    def formula(person, period, parameters):
        if not above_the_line(parameters, period, ["alimony_expense_ald"]):
            return 0
        eligible = alimony_under_old_rules(person, period, parameters)
        return person("alimony_expense", period) * eligible
