from policyengine_us.model_api import *


class ma_medicaid_ltss_receives_eaedc(Variable):
    value_type = bool
    entity = Person
    label = "Massachusetts Medicaid LTSS person-level verified EAEDC recipient"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Massachusetts institutional Medicaid LTSS applicant is "
        "individually verified as an Emergency Aid to the Elderly, Disabled "
        "and Children (EAEDC) recipient. Under 130 CMR 520.015(A), the "
        "income of an EAEDC recipient is noncountable in full; under "
        "130 CMR 519.002(D), EAEDC receipt confers automatic MassHealth "
        "Standard categorical eligibility only at age 65+. For single-person "
        "SPM units, a verified positive ma_eaedc grant is also attributed "
        "automatically to that sole member; multi-person SPM units require "
        "this person-level flag rather than attributing an SPM-unit grant to "
        "every member. Month-scoped (resets to False in other months)."
    )
    reference = (
        "https://www.sec.state.ma.us/reg_pub/pdf/100/130519.pdf#page=2",
        "https://www.sec.state.ma.us/reg_pub/pdf/100/130520.pdf#page=19",
    )

    def formula(person, period, parameters):
        return False
