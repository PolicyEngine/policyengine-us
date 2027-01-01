from policyengine_us.model_api import *


class nc_tanf_countable_trust_income(Variable):
    value_type = float
    entity = Person
    label = "North Carolina TANF countable income from trusts and estates"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NC
    # 10A NCAC 71W .0408(d)(9)
    reference = "https://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2071%20-%20adult%20and%20family%20support/subchapter%20w/10a%20ncac%2071w%20.0408.pdf#page=1"

    def formula(person, period, parameters):
        return max_(person("estate_income", period), 0)
