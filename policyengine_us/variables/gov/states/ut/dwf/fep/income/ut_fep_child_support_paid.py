from policyengine_us.model_api import *


class ut_fep_child_support_paid(Variable):
    value_type = float
    entity = Person
    label = "Qualifying child support paid for Utah FEP"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=125",
        "https://jobs.utah.gov/Infosource/eligibilitymanual/400_Income_Standards/441-4_Child_Support_Paid_Deduction_-_Financial.htm",
    )
    defined_for = StateCode.UT
    documentation = (
        "Report legally owed child support actually paid in the month for "
        "someone outside the financial assistance unit. Exclude tax intercepts. "
        "An amount entered for a month, zero included, counts for that month. "
        "Months without an entry share the rest of child_support_expense."
    )

    def formula(person, period, parameters):
        return person.filled_array(0)
