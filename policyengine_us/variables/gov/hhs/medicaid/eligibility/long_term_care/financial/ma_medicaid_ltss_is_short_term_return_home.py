from policyengine_us.model_api import *


class ma_medicaid_ltss_is_short_term_return_home(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Massachusetts Medicaid LTSS certified short-term return home (<= 6 months)"
    documentation = (
        "Whether a single Massachusetts long-term-care resident with no "
        "eligible dependents in the home is certified in writing by a "
        "competent medical authority as likely to return home within six "
        "months after the month of admission, qualifying for the 100% FPL "
        "former-home maintenance deduction (130 CMR 520.026(D)(1)-(2))."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/130-CMR-520-026",
    )
    default_value = False

    def formula(person, period, parameters):
        return False
