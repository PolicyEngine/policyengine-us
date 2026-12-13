from policyengine_us.model_api import *


class nv_ccdp_countable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    label = "Railroad benefits counted by Nevada Child Care and Development"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NV
    reference = (
        # PDF pages 30-31, 63-64
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/Child_Care_Manual_July_2024.pdf#page=30",
    )

    def formula(person, period, parameters):
        return person("railroad_benefits", period)

    def formula_2024_07_01(person, period, parameters):
        p = parameters(period).gov.states.nv.dwss.ccdp.income
        gross = max_(person("railroad_benefits", period), 0)
        retroactive = max_(person("railroad_benefits_retroactive_lump_sum", period), 0)
        nonretroactive = max_(
            person("railroad_benefits_nonretroactive_lump_sum", period), 0
        )
        retroactive = min_(retroactive, gross)
        nonretroactive = min_(nonretroactive, gross - retroactive)
        # Each annual input represents one payment. CCDP spreads the excess
        # over the 12-month certification period, approximated here by the
        # calendar year. The exemption took effect in July 2024, so this
        # annual amount applies it from 2025.
        excess = max_(retroactive - p.lump_sum_exemption, 0) + max_(
            nonretroactive - p.lump_sum_exemption, 0
        )
        recurring = person("railroad_benefits_excluding_retroactive_lump_sum", period)
        return recurring + excess
