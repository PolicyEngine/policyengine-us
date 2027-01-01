from policyengine_us.model_api import *


class KSCCAPCaretakerStatus(Enum):
    UNSTATED = "Use the inferred caretaker status"
    CARETAKER = "Caretaker"
    OUTSIDE_CASE = "Outside the child care case"


class ks_ccap_caretaker_status(Variable):
    value_type = Enum
    possible_values = KSCCAPCaretakerStatus
    default_value = KSCCAPCaretakerStatus.UNSTATED
    entity = Person
    label = "Reported Kansas CCAP caretaker status"
    definition_period = MONTH
    reference = "https://content.dcf.ks.gov/ees/keesm/Current/keesm4400.htm#4410"
    documentation = (
        "Report each person's role for the monthly activity test. From January "
        "2026 the role also determines who counts for income and family size, "
        "and a child outside the case gets no aid."
    )

    def formula(person, period, parameters):
        return np.full(person.count, KSCCAPCaretakerStatus.UNSTATED.index)
