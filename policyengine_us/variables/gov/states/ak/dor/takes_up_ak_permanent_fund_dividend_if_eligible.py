from policyengine_us.model_api import *


class takes_up_ak_permanent_fund_dividend_if_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Takes up the Alaska Permanent Fund Dividend if eligible"
    documentation = (
        "Whether Alaska pays this person the Permanent Fund Dividend and any "
        "energy relief when they pass ak_permanent_fund_dividend_eligible. Set "
        "this to false for someone who did not apply or who fails a test "
        "the entries cannot resolve, such as a move into Alaska during the "
        "prior year. From 2026, the model checks supplied prior-year state "
        "and status and the applicant's birth year. Take-up defaults to "
        "true, so a household calculation pays every "
        "eligible Alaska resident unless an input says otherwise. "
        "See docs/validation/alaska-pfd.md."
    )
    definition_period = YEAR
    default_value = True
