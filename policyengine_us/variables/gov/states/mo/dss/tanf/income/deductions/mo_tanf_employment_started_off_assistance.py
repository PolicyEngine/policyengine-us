from policyengine_us.model_api import *


class mo_tanf_employment_started_off_assistance(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF earner started the current job off cash assistance"
    definition_period = MONTH
    defined_for = StateCode.MO
    documentation = (
        "Set to true for each month in which the earner still works at a job "
        "they started while off Temporary Assistance, including a job already "
        "held at initial application. When omitted, current unit enrollment "
        "or qualifying recent receipt is used as evidence of eligibility."
    )
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.040",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30/",
    )
