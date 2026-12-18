from policyengine_us.model_api import *


class nc_scca_is_graduate_student(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "In graduate or postgraduate studies for NC SCCA"
    documentation = (
        "The student's postsecondary enrollment is graduate or postgraduate study."
    )
    reference = "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0905.pdf"
