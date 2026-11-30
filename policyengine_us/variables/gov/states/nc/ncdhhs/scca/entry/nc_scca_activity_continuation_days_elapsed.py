from policyengine_us.model_api import *


class nc_scca_activity_continuation_days_elapsed(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    label = "Days elapsed under NC SCCA activity continuation"
    documentation = "Whole days elapsed, starting at zero, for an existing recipient who meets the conditions for continuation after an absence, loss of work or end of studies. The default indicates no qualifying continuation."
    reference = "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0905.pdf"
    default_value = -1
