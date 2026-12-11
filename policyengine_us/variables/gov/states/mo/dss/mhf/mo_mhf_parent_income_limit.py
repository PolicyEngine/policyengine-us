from policyengine_us.model_api import *


class mo_mhf_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Missouri MHF parent income limit"
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.MO
    reference = (
        "https://dssmanuals.mo.gov/family-mo-healthnet-magi/1810-000-00/1810-020-00/1810-020-10/",
        "https://dssmanuals.mo.gov/family-mo-healthnet-magi/1805-000-00/1805-030-00/1805-030-20/1805-030-20-20/1805-030-20-20-05/",
        "https://dssmanuals.mo.gov/family-mo-healthnet-magi/magi-appendix-a/",
    )
    documentation = (
        "January income limit as a share of the calendar year's federal poverty "
        "guideline, consistent with the annual MAGI Medicaid eligibility model. "
        "Use mo_mhf_parent_income_limit_monthly for the schedule in a specific month."
    )

    def formula(person, period, parameters):
        # Preserve the annual model's January snapshot (including the adult
        # expansion eligibility route, which also uses January parameters).
        return person("mo_mhf_parent_income_limit_monthly", period.first_month)
