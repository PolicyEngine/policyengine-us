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
        "household's existing care expense inputs. If you enter costs for "
        "one month or child, enter them for every month and every child. "
        "Also include all child costs in childcare_expenses, since the "
        "pooled deduction uses only that total for children. A child "
        "claimed elsewhere can count with known payer hours if you enter "
        "each child's costs or the child is the only one in the home."
    )
