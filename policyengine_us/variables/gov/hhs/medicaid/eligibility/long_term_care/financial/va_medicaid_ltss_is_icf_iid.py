from policyengine_us.model_api import *


class va_medicaid_ltss_is_icf_iid(Variable):
    value_type = bool
    entity = Person
    label = "Virginia institutional applicant resides in an ICF/IID"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicator that a Virginia institutional Medicaid LTSS applicant "
        "resides in an Intermediate Care Facility for Individuals with "
        "Intellectual Disabilities (ICF/IID). Under 12VAC30-10-150, Virginia "
        "covers ICF/IID services under the 300% special-income categorically "
        "needy pathway but expressly excludes ICF/IID services from medically "
        "needy coverage; over-cap VA ICF/IID stays therefore return UNMODELED "
        "rather than INSTITUTIONAL_MEDICALLY_NEEDY. A monthly formula resets "
        "this input to False in unspecified months."
    )
    reference = (
        "https://law.lis.virginia.gov/admincode/title12/agency30/chapter10/section150/",
    )

    def formula(person, period, parameters):
        return False
