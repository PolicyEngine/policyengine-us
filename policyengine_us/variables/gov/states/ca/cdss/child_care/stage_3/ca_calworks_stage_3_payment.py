from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.childcare._family_care_bill import (
    family_charges,
)


class ca_calworks_stage_3_payment(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs Stage 3 child care payment"
    unit = USD
    definition_period = MONTH
    defined_for = "ca_calworks_stage_3_eligible"
    reference = "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?sectionNum=10372.5.&lawCode=WIC"

    def formula(person, period, parameters):
        # Uses same RMR payment structure as Stage 1 and Stage 2
        payment_standard = person("ca_calworks_child_care_payment_standard", period)
        time_coefficient = person("ca_calworks_child_care_time_coefficient", period)
        payment_factor = person("ca_calworks_child_care_payment_factor", period)
        childcare_expenses = family_charges(person, period.this_year) / MONTHS_IN_YEAR

        return min_(
            payment_standard * time_coefficient * payment_factor,
            childcare_expenses,
        )
