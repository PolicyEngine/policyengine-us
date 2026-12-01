from policyengine_us.model_api import *


class va_tanf_dependent_care_expenses(Variable):
    value_type = float
    entity = Person
    label = "Virginia TANF monthly expenses for this care recipient"
    unit = USD
    definition_period = MONTH
    default_value = -1
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=55"
    documentation = (
        "Enter the recipient's qualifying out-of-pocket expenses for the "
        "budget month, including zero if none. Leave unset to use the "
        "household's existing care expense inputs. If both itemized child "
        "expenses and total childcare_expenses are supplied, the total "
        "includes the itemized child expenses."
    )
