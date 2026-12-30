from policyengine_us.model_api import *


class nc_scca_adult_incapacity(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Unable to work or train and provide care for NC SCCA"
    documentation = "The local purchasing agency has determined that the adult cannot work or train for employment and cannot provide care for the child. False means that no such finding is entered. Without one, the model counts an adult who is incapable of self-care or receives SSI or disability benefits."
    reference = "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0905.pdf"
