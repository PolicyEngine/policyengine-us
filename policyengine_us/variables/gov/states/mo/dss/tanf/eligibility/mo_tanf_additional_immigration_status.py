from policyengine_us.model_api import *


class MOTANFAdditionalImmigrationStatus(Enum):
    NONE = "No additional status"
    AMERASIAN_IMMIGRANT = "Amerasian immigrant"
    LPR_WITH_PRIOR_EXEMPT_STATUS = "Lawful permanent resident with prior exempt status"
    BATTERED_IMMIGRANT = "Qualified battered immigrant"
    CANADIAN_BORN_AMERICAN_INDIAN = "Qualifying American Indian born in Canada"
    TRAFFICKING_VICTIM = "Qualifying trafficking victim"
    COFA_CITIZEN = "Citizen of a Compact of Free Association country"


class mo_tanf_additional_immigration_status(Variable):
    value_type = Enum
    possible_values = MOTANFAdditionalImmigrationStatus
    default_value = MOTANFAdditionalImmigrationStatus.NONE
    entity = Person
    label = "Additional immigration status for Missouri Temporary Assistance"
    definition_period = MONTH
    documentation = (
        "Provide a status here for categories missing from immigration_status. "
        "A reported category takes precedence over immigration_status. For a lawful "
        "permanent resident, report prior exempt status only when it qualifies "
        "under DSS Manual 0205.040.05.15. An American Indian born in Canada "
        "must have at least one-half American Indian blood."
    )
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-040-05-05/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-040-05-15/",
    )
    defined_for = StateCode.MO
