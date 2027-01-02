from policyengine_us.model_api import *
from policyengine_us.variables.gov.doe.high_efficiency_electric_home_rebate._home_cap import (
    within_home_cap,
)

# DOE program requirements, Section 4.1.2, share one cap across both appliances.
ONE_CAP = ["electric_heat_pump_clothes_dryer", "electric_stove_cooktop_range_or_oven"]


class high_efficiency_electric_home_rebate(Variable):
    value_type = float
    entity = TaxUnit
    label = "High efficiency electric home rebate"
    definition_period = YEAR
    unit = USD
    reference = [
        "https://www.law.cornell.edu/uscode/text/42/18795a",
        "https://www.energy.gov/sites/default/files/2024-12/program-requirements-and-application-instructions_121624.pdf.pdf#page=58",
    ]

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.doe.high_efficiency_electric_home_rebate
        # Sum (capped) per-expenditure rebates if there are any elements.
        if p.elements == []:
            return 0
        shared = [i for i in p.elements if i in ONE_CAP]
        rebates = add(
            tax_unit,
            period,
            ["capped_" + i + "_rebate" for i in p.elements if i not in ONE_CAP],
        )
        if shared:
            pair = add(tax_unit, period, ["capped_" + i + "_rebate" for i in shared])
            cap = max(p.cap[i] for i in shared)
            rebates = rebates + within_home_cap(tax_unit, pair, cap)
        return within_home_cap(tax_unit, rebates, p.cap.total)
