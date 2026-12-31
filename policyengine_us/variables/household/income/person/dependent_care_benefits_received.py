from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.retirement._ira_supplied_contributions import (
    supplied_amount,
)
from policyengine_us.variables.household.income.person.dependent_care_employer_benefits import (
    form_2441_line_15,
)


class dependent_care_benefits_received(Variable):
    value_type = float
    entity = Person
    label = "Dependent care benefits received after forfeitures and carryforwards"
    documentation = (
        "This year's dependent care benefits less amounts forfeited or carried "
        "forward, or the taxable amount if higher. If you also used benefits "
        "from last year, enter the total received from both years in "
        "dependent_care_benefits_received_reported. Supply that rather than "
        "this variable, because an input here replaces the formula for every "
        "person in the simulation that year."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.irs.gov/pub/irs-prior/f2441--2025.pdf#page=2"

    def formula(person, period, parameters):
        # Line 26 is part of the benefits received, not an additional payment.
        # It can establish a higher amount when prior-year benefits were used
        # (line 13), for which there is no general input.
        received = max_(
            form_2441_line_15(person, period),
            person("taxable_dependent_care_benefits_reported", period),
        )
        taxable = supplied_amount(person, "taxable_dependent_care_benefits", period)
        if taxable is not None:
            received = max_(received, taxable)
        reported = person("dependent_care_benefits_received_reported", period)
        return where(reported >= 0, reported, received)
