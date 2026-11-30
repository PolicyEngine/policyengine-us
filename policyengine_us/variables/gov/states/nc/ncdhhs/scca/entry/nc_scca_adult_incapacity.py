from policyengine_us.model_api import *


class nc_scca_adult_incapacity(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Unable to work or train and provide care for NC SCCA"
    documentation = "Set to the agency's determination when known. Inability to care for oneself is a proxy."
    reference = "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0905.pdf"

    def formula(person, period, parameters):
        return person("is_incapable_of_self_care", period.this_year)
