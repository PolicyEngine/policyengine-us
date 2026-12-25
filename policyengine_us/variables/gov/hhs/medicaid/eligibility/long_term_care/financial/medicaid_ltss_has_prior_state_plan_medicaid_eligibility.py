from policyengine_us.model_api import *


class medicaid_ltss_has_prior_state_plan_medicaid_eligibility(Variable):
    value_type = bool
    entity = Person
    label = "Has prior determination of State-plan Medicaid eligibility"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when the applicant already had an active determination of "
        "eligibility for medical assistance under the State Medicaid plan "
        "before receiving a qualifying State Veterans Home VA pension "
        "(42 U.S.C. § 1396a(r)(1)(B)(i)(I)). Enables the statutory exclusion "
        "of State Veterans Home VA pension amounts in excess of $90 per month "
        "even on a first LTSS determination. A monthly formula resets this "
        "input to False in unspecified months."
    )
    reference = "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396a.htm"

    def formula(person, period, parameters):
        return False
