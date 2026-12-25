from policyengine_us.model_api import *


class wi_works_in_unsubsidized_employment(Variable):
    value_type = bool
    entity = Person
    label = "In unsubsidized employment for Wisconsin Works"
    definition_period = MONTH
    documentation = (
        "Whether the person works in a job whose employer receives no wage "
        "subsidy in this month. Positive usual weekly hours serve as a proxy "
        "when monthly employment and subsidy status are unavailable."
    )
    reference = "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/147/1"

    def formula(person, period, parameters):
        return person("weekly_hours_worked_before_lsr", period.this_year) > 0
