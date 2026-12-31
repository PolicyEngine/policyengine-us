from policyengine_us.model_api import *


class KSCCAPWorkCapacity(Enum):
    UNSTATED = "Use disability status"
    ABLE = "Able to work"
    UNABLE = "Documented inability to work"


class ks_ccap_work_capacity(Variable):
    value_type = Enum
    possible_values = KSCCAPWorkCapacity
    default_value = KSCCAPWorkCapacity.UNSTATED
    entity = Person
    label = "Kansas CCAP work capacity"
    definition_period = MONTH
    reference = "https://content.dcf.ks.gov/ees/keesm/Current/keesm2835.htm"
    documentation = (
        "Report ability to work or documented inability for the benefit "
        "month. The exception still requires another qualifying worker."
    )

    def formula(person, period, parameters):
        return np.full(person.count, KSCCAPWorkCapacity.UNSTATED.index)
