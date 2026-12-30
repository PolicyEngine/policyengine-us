from policyengine_us.model_api import *


class id_katie_beckett_family_premium(Variable):
    entity = Person
    value_type = float
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ID
    label = "Reported Idaho Katie Beckett monthly family premium"
    documentation = (
        "Enter the full monthly amount assessed by Idaho for the responsible "
        "adult on a covered child. Include sibling assessments in the total. "
        "Report each billed month. A negative amount means unknown. A missing "
        "amount does not imply a waiver and does not affect eligibility."
    )
    default_value = -1
    reference = (
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=59",
        "https://healthandwelfare.idaho.gov/services-programs/medicaid-health/katie-beckett",
        "https://legislature.idaho.gov/statutesrules/idstat/Title56/T56CH22/SECT56-2203/",
    )

    def formula(person, period, parameters):
        return -1
