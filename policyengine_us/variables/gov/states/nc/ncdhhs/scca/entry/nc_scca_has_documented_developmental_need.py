from policyengine_us.model_api import *


class nc_scca_has_documented_developmental_need(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Has a documented developmental need for NC SCCA"
    documentation = "The agency has documented a developmental delay or risk of delay and determined that child care is needed."
    reference = "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0907.pdf"
