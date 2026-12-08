from policyengine_us.model_api import *


class nc_tanf_child_support_routed_to_iv_d(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    set_input = set_input_divide_by_period
    label = "North Carolina Work First child support routed to IV-D Accounting"
    unit = USD
    documentation = (
        "Amount routed through IV-D Accounting. Supply the amount on the "
        "person who reports the support. If unspecified, Work First enrollment "
        "stands in for assignment of that month's support to IV-D."
    )
    # 10A NCAC 71W .0408(e)(3)
    reference = "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2071%20-%20adult%20and%20family%20support/subchapter%20w/subchapter%20w%20rules.pdf#page=8"
    defined_for = StateCode.NC

    def formula(person, period, parameters):
        enrolled = person.spm_unit("is_tanf_enrolled", period)
        return where(enrolled, person("child_support_received", period), 0)
