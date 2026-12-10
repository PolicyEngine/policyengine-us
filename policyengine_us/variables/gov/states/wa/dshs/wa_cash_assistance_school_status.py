from policyengine_us.model_api import *


class WACashAssistanceSchoolStatus(Enum):
    UNSPECIFIED = "Use annual school indicators"
    NOT_ENROLLED = "Out of school"
    ENROLLED = "Enrolled in an educational program"
    QUALIFYING_SECONDARY = (
        "Full-time secondary school or equivalent training with acceptable progress"
    )
    SFA_SPECIAL_EDUCATION = "Qualifying special education for State Family Assistance"


class wa_cash_assistance_school_status(Variable):
    value_type = Enum
    possible_values = WACashAssistanceSchoolStatus
    default_value = WACashAssistanceSchoolStatus.UNSPECIFIED
    entity = Person
    label = "Monthly school status for Washington cash assistance"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0070",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005",
    )
    documentation = (
        "Include approved home school and breaks after an enrolled term when the student plans to return. "
        "Use QUALIFYING_SECONDARY for an unfinished program when the school confirms full-time attendance "
        "and acceptable progress. Use SFA_SPECIAL_EDUCATION for qualifying special education when the "
        "student does not also meet the qualifying secondary criteria."
    )

    def formula(person, period, parameters):
        # Treat a supplied status as specific to its month.
        return person.filled_array(WACashAssistanceSchoolStatus.UNSPECIFIED)
