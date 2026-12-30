from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.childcare._family_care_bill import (
    family_charges,
)


class ca_calworks_child_care_payment(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs Child Care payment"
    unit = USD
    definition_period = MONTH
    defined_for = "ca_calworks_child_care_eligible"

    def formula(person, period, parameters):
        payment_standard = person("ca_calworks_child_care_payment_standard", period)
        # Scale up hourly/daily/weekly values to month.
        time_coefficient = person("ca_calworks_child_care_time_coefficient", period)
        # Payment factor is a multiplier for disability, weekend service, etc.
        payment_factor = person("ca_calworks_child_care_payment_factor", period)
        childcare_expenses = family_charges(person, period.this_year) / MONTHS_IN_YEAR

        return min_(
            payment_standard * time_coefficient * payment_factor,
            childcare_expenses,
        )
