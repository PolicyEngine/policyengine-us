from policyengine_us.model_api import *


class mn_k12_qualifying_children(Variable):
    value_type = int
    entity = TaxUnit
    label = "Minnesota K-12 qualifying children count"
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0674",
        "https://www.revenue.state.mn.us/sites/default/files/2026-07/m1ed-25.pdf",
        "https://www.revisor.mn.gov/statutes/cite/290.0674#stat.290.0674.1a",
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1ed-26.pdf#page=1",
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1-inst-26_1.pdf#page=19",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        # Minn. Stat. 290.0674, subd. 1a(d) gives "qualifying child" the
        # meaning in IRC 32(c)(3), and the credit counts those in grades K-12.
        # The IRC 32(c)(3)(D) identification rule applies only to the federal
        # credit; Schedule M1ED asks for each child's name and date of birth.
        is_k12 = tax_unit.members("is_in_k12_school", period)
        is_qualifying_child = tax_unit.members("is_eitc_qualifying_child", period)
        return tax_unit.sum(is_k12 & is_qualifying_child)
