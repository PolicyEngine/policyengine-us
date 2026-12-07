from policyengine_us.model_api import *


class mo_medicaid_ltss_is_certified_sheltered_workshop_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Missouri Medicaid LTSS certified extended-employment sheltered-workshop eligible"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Missouri institutional Medicaid LTSS applicant is "
        "certified eligible for extended employment at a sheltered workshop "
        "under Mo. Rev. Stat. ch. 178, in which case all earned income "
        "(including earnings from non-workshop employers) is excluded from "
        "eligibility and vendor-surplus budgeting under Mo. Rev. Stat. "
        "§ 208.152.11. Month-scoped (resets to False in other months)."
    )
    reference = "https://revisor.mo.gov/main/OneSection.aspx?section=208.152"

    def formula(person, period, parameters):
        return False
