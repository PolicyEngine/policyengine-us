from policyengine_us.model_api import *


class AlTanfSecondarySchoolStatus(Enum):
    UNKNOWN = "Unknown"
    FULL_TIME = "Full-time secondary school or approved training"
    NOT_FULL_TIME = "No full-time secondary school or approved training"


class al_tanf_secondary_school_status(Variable):
    value_type = Enum
    possible_values = AlTanfSecondarySchoolStatus
    default_value = AlTanfSecondarySchoolStatus.UNKNOWN
    entity = Person
    definition_period = MONTH
    label = "Monthly secondary school status for Alabama TANF"
    documentation = (
        "Use NOT_FULL_TIME starting the month after full-time attendance ends. "
        "The annual secondary-school flag serves as an estimate for UNKNOWN."
    )
    reference = (
        "https://dhr.alabama.gov/wp-content/uploads/2024/09/2024-State-Plan-TANF.pdf#page=2",
        "https://dhr.alabama.gov/wp-content/uploads/2023/10/DHR-FAD-595-Oct.23.pdf#page=1",
    )
