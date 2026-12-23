from policyengine_us.model_api import *


class oh_owf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Ohio OWF gross earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.OH
    # Paragraphs (E)(1) and (E)(2)
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20"
    documentation = (
        "Gross earned income in whole dollars. The model takes income as already "
        "converted to a monthly amount."
    )

    def formula(person, period, parameters):
        gross = person("tanf_gross_earned_income", period)
        # Drop the cents for each person before any disregard. Round to cents
        # first, so float error just below a whole dollar cannot drop a dollar.
        return np.trunc(np.round(gross.astype(np.float64), 2))
