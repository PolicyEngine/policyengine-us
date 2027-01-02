from policyengine_us.model_api import *


class nc_scca_child_need_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Has a child-specific need for NC SCCA"
    defined_for = StateCode.NC
    reference = (
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0906.pdf",
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0907.pdf",
        # PDF pages 12-16
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=12",
    )

    def formula(person, period, parameters):
        developmental_need = person("nc_scca_has_documented_developmental_need", period)
        eligible = person("nc_scca_child_eligible", period)
        return person("nc_scca_cps_eligible", period) | (eligible & developmental_need)
