from policyengine_us.model_api import *


class IAFIPImmigrationException(Enum):
    NONE = "No additional Iowa exception"
    US_NATIONAL = "U.S. national"
    BATTERED_NONCITIZEN = "Qualifies under Iowa Code section 239B.2B"
    AMERASIAN = "Amerasian admitted under 8 USC 1612(a)(2)(A)(ii)(V)"
    TRAFFICKING_VICTIM = "Certified trafficking victim under Public Law 106-386"
    IRAQI_AFGHAN_IMMIGRANT = (
        "Iraqi or Afghan immigrant treated as a refugee under the rule"
    )
    PRE_1996_RESIDENT = (
        "Qualified noncitizen who resided in the U.S. before August 22, 1996"
    )
    MILITARY_RELATIVE = "Qualified spouse, unmarried dependent child or unremarried surviving spouse of qualifying service member"


class ia_fip_immigration_exception(Variable):
    value_type = Enum
    entity = Person
    possible_values = IAFIPImmigrationException
    default_value = IAFIPImmigrationException.NONE
    label = "Additional Iowa FIP immigration eligibility category"
    definition_period = MONTH
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=9",
        "https://www.legis.iowa.gov/docs/code/239B.2B.pdf#page=1",
    )
    documentation = (
        "Iowa's rule describes the service member behind MILITARY_RELATIVE as "
        "a qualified noncitizen. The caller decides whether the relative and "
        "the service member meet the rule."
    )
