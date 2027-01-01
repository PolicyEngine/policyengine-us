from policyengine_us.model_api import *


class mo_tanf_two_thirds_disregard_months_used(Variable):
    value_type = int
    entity = Person
    label = "Missouri TANF two-thirds earnings disregard months already used"
    definition_period = MONTH
    defined_for = StateCode.MO
    default_value = 0
    documentation = (
        "Months of the current two-thirds disregard entitlement used before "
        "the calculation month. Retain the exhausted count until the person "
        "has gone 12 consecutive months without Temporary Assistance."
    )
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.040",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-20/",
    )
