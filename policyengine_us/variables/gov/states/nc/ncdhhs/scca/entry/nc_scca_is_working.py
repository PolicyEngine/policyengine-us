from policyengine_us.model_api import *


class nc_scca_is_working(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Working for wages in the NC SCCA service month"
    documentation = "Set from known monthly employment. Annual wages are a proxy when monthly work status is unavailable."
    reference = "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0905.pdf"

    def formula(person, period, parameters):
        return person("employment_income", period.this_year) > 0
