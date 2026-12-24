from policyengine_us.model_api import *


class ar_tea_maximum_benefit(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arkansas TEA maximum benefit"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://codeofarrules.arkansas.gov/Rules/Rule?chapterID=186&levelType=section&partID=792&sectionID=52628&subChapterID=230&subPartID=7992&titleID=20",
        "https://codeofarrules.arkansas.gov/Rules/Rule?chapterID=186&levelType=section&partID=792&sectionID=52681&subChapterID=230&subPartID=7993&titleID=20",
    )
    defined_for = StateCode.AR

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea.payment_standard
        unit_size = spm_unit("spm_unit_size", period.this_year)
        outside = ~spm_unit.members("ar_tea_unit_member", period)
        payment_size = unit_size - spm_unit.sum(outside).astype(int)
        capped_size = min_(max_(payment_size, 1), p.max_unit_size)
        return where(payment_size > 0, p.amount[capped_size], 0)
