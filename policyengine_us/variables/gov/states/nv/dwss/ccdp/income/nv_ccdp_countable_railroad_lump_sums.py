from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import railroad_lump_sums


class nv_ccdp_countable_railroad_lump_sums(Variable):
    value_type = float
    entity = Person
    label = (
        "Railroad lump sums counted by the Nevada Child Care and Development Program"
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NV
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/Child_Care_Manual_July_2024.pdf#page=63"

    def formula(person, period, parameters):
        # MS 306.24: "Exempt lump sum payments in the amount of $5,000 or less.
        # Count as income any portion which is in excess of $5,000." The two
        # inputs hold different payments, so each has its own exemption.
        p = parameters(period).gov.states.nv.dwss.ccdp.income.countable_income
        retroactive, other = railroad_lump_sums(person, period)
        return max_(retroactive - p.lump_sum_exemption, 0) + max_(
            other - p.lump_sum_exemption, 0
        )
