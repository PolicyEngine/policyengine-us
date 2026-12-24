from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.oh.odjfs.owf.income.oh_owf_gross_earned_income import (
    drop_cents,
)


class oh_owf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Ohio OWF gross unearned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.OH
    # Paragraphs (E)(1) and (E)(2)
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20"
    documentation = (
        "Gross unearned income in whole dollars. The model takes income as already "
        "converted to a monthly amount."
    )

    def formula(person, period, parameters):
        gross = person("tanf_gross_unearned_income", period)
        # Drop the cents for each person before any disregard.
        return drop_cents(gross)
