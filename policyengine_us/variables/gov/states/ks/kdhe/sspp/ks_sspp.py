from policyengine_us.model_api import *


class ks_sspp(Variable):
    value_type = float
    entity = Person
    label = "Kansas State Supplemental Payment"
    unit = USD
    definition_period = MONTH
    defined_for = "ks_sspp_eligible"
    reference = (
        "https://www.kslegislature.gov/b2025_26/laws/039_000_0000_chapter/039_009_0000_article/039_009_0072_section/039_009_0072_k/",
        "https://khap.kdhe.ks.gov/kfmam/policydocs/state%20supplemental%20payment%20program%20policy%20memo.pdf#page=2",
    )
    adds = ["gov.states.ks.kdhe.sspp.payment.amount"]
