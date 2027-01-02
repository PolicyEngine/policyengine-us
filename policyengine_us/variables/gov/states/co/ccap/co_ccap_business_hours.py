from policyengine_us.model_api import *


class co_ccap_business_hours(Variable):
    value_type = float
    entity = Person
    label = "Verified Colorado CCCAP hours in self-employment"
    documentation = (
        "Hours for the business the caretaker is verifying for this month. "
        "Use the same period as the verified profit. Supply zero for a month "
        "without that work. A missing value is represented by -1. "
        "For a job and a business, enter co_ccap_work_hours, co_ccap_work_wages, "
        "co_ccap_business_hours and co_ccap_business_profit each month to "
        "test each activity separately. Missing hours leave that activity "
        "to annual records. With annual wages and missing work hours (-1), "
        "positive monthly business hours flag both a job and a business. "
        "The annual calculation then waives the minimum-wage floor on wages. "
        "Reported hours without pay count as unpaid. "
        "With combined hours and partnership profit but "
        "no separate self-employment earnings, wages must cover the minimum "
        "for all reported hours."
    )
    definition_period = MONTH
    defined_for = StateCode.CO
    default_value = -1
    reference = "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12277&fileName=8%20CCR%201403-1#page=19"

    def formula(person, period, parameters):
        # Verification applies to the reported month.
        return person.filled_array(-1)
