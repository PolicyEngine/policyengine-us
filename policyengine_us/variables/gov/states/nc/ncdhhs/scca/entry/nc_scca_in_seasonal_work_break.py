from policyengine_us.model_api import *


class nc_scca_in_seasonal_work_break(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "On a qualifying seasonal work break during NC SCCA certification"
    documentation = "The agency has confirmed a temporary interruption between regular work seasons and the existing certification still covers this month."
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-11-BLACK-CN-26-06.pdf#page=16",
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.21#p-98.21(a)(1)(ii)(B)",
    )
