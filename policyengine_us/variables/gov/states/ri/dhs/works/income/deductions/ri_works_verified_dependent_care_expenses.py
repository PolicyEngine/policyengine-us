from policyengine_us.model_api import *


class ri_works_verified_dependent_care_expenses(Variable):
    value_type = float
    entity = Person
    label = "Verified outside-household dependent care expenses paid for this person"
    documentation = (
        "Enter the amount paid in the calendar month for verified care from "
        "outside the recipient's household. Enter zero if no payment qualifies. "
        "A reported amount for any child replaces the annual childcare total for "
        "the unit that month. Unreported children then count as having no paid "
        "care. An adult's report replaces that person's monthly estimate. "
        "The model spreads remaining annual expenses across unreported "
        "months. The default of -1 indicates that no amount was reported."
    )
    unit = USD
    definition_period = MONTH
    default_value = -1
    # PDF pages 108-109
    reference = "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13277_20250226153243922.pdf#page=108"
    defined_for = StateCode.RI

    def formula(person, period, parameters):
        # Use only reports for the calculation month.
        return person.filled_array(-1)
