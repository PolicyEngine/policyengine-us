from policyengine_us.model_api import *


class id_liheap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Idaho LIHEAP regular heating assistance"
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = (
        # PDF pages 8-9
        "https://liheapch.acf.gov/docs/2026/state-plans/ID_Plan_2026.pdf#page=8",
        # PDF pages 8-9
        "https://liheapch.acf.gov/docs/2027/state-plans/ID_Plan_2027.pdf#page=8",
        # IDAPA 16.03.08.200.07, in force from July 1, 2026.
        "https://adminrules.idaho.gov/rules/current/16/160308.pdf#page=5",
        # IDAPA 16.04.14.001.02 and 152.02, in force for all of FY2026 heating.
        # PDF pages 3, 6
        "https://web.archive.org/web/20250910171431id_/https://adminrules.idaho.gov/rules/current/16/160414.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.dhw.liheap.payment
        income_eligible = spm_unit("id_liheap_income_eligible", period)
        cost = spm_unit("id_liheap_estimated_heating_cost", period)
        heat_in_rent = spm_unit("heat_expense_included_in_rent", period)
        # Plan 2.3 requires the household to pay for heat. has_heating_expense
        # reads the primary fuel's bill, or can be set directly; the bill does
        # not set the amount.
        pays_for_heat = spm_unit("has_heating_expense", period)
        # IDAPA 16.03.08.200.07 and plan 2.3 accept heating costs paid
        # "either directly or through rental costs", as a designated portion
        # of rent. Those renters qualify like direct payers, by fuel and area.
        designated = spm_unit("id_liheap_heat_designated_in_rent", period)
        # Heat in rent without a designated portion is no specific heating-cost
        # obligation. Its base is zero from FY2026, when plan 2.5 makes these
        # households ineligible; the FY2027 plan omits that sentence but keeps
        # the designated-portion requirement. FY2025 paid them the rent column.
        # Other subsidized tenants paying for heat follow the general chart.
        return income_eligible & where(
            heat_in_rent,
            (p.rent > 0) | (designated & (cost > 0)),
            (cost > 0) & pays_for_heat,
        )
