from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.aabd._budget import resources


class ne_aabd_countable_resources(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Nebraska AABD individual countable resources including deemed amounts"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.NE
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%202%20%2806-06-2022%29.pdf#page=27"

    def formula_2021_01_01(person, period, parameters):
        return resources(person, period, parameters)
