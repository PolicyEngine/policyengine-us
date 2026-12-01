from policyengine_us.model_api import *


class ms_tanf_need_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Mississippi TANF need standard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.mdhs.ms.gov/wp-content/uploads/2019/07/TANF-Manual-Revised_7.19.pdf#page=887",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=969",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.tanf.need_standard
        size = spm_unit("spm_unit_size", period.this_year)
        table_size = min_(size, p.max_table_size).astype(int)
        additional_people = max_(size - p.max_table_size, 0)
        return p.amount[table_size] + additional_people * p.additional_person
