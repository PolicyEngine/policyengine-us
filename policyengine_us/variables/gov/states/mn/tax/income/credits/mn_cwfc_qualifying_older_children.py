from policyengine_us.model_api import *


class mn_cwfc_qualifying_older_children(Variable):
    value_type = int
    entity = TaxUnit
    label = "Minnesota working family credit qualifying older children"
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0671#stat.290.0671.1a",
        "https://www.revenue.state.mn.us/sites/default/files/2026-01/m1dqc-25.pdf#page=3",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.credits.cwfc.wfc.additional
        person = tax_unit.members
        # Minn. Stat. 290.0671, subd. 1a defines a qualifying older child as
        # an IRC 32(c) qualifying child that attained at least age 18. IRC
        # 32(c)(3) uses the IRC 152(c)(3) age test (under 19, under 24 if a
        # full-time student, or any age if permanently and totally disabled)
        # and the IRC 152(c)(2) relationship test. Schedule M1DQC steps 4-8
        # follow it: an 18-year-old qualifies whether or not a student, a 19-
        # to 23-year-old only as a full-time student, and a disabled child
        # aged 18 or older always.
        qualifying_child = person("is_eitc_qualifying_child", period)
        age = person("age", period)
        return tax_unit.sum(qualifying_child & (age >= p.age_threshold))
