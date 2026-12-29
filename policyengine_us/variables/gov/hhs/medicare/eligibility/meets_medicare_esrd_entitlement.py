from policyengine_us.model_api import *


class meets_medicare_esrd_entitlement(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Medicare end-stage renal disease entitlement conditions"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Whether the person meets 42 U.S.C. 426-1: medically determined to "
        "have end-stage renal disease requiring dialysis or a kidney "
        "transplant; fully or currently insured, entitled to monthly Social "
        "Security or Railroad Retirement benefits, or the spouse or dependent "
        "child of such a person; has applied; and is past the waiting period "
        "that starts with a course of dialysis. The model holds none of these "
        "facts, so this is an input."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/426-1"
