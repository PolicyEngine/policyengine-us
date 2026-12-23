from policyengine_us.model_api import *


class assigned_md_premium_assistance(Variable):
    value_type = float
    entity = TaxUnit
    label = "Assigned Maryland Premium Assistance"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://regs.maryland.gov/us/md/exec/comar/14.35.21.02#B(1)",
        "https://regs.maryland.gov/us/md/exec/comar/14.35.21.03#A",
        "https://regs.maryland.gov/us/md/exec/comar/14.35.21.06#A",
    )
    documentation = (
        "Maryland Premium Assistance for a tax unit that takes up Marketplace "
        "coverage, and zero otherwise. Only an enrollee is eligible (COMAR "
        "14.35.21.03A): a qualified individual enrolled in a qualified health "
        "plan through the Individual Exchange (COMAR 14.35.21.02B(1)). The "
        "Exchange sends the subsidy to the enrollee's carrier (COMAR "
        "14.35.21.06A). Take-up is effective_takes_up_aca, as in "
        "assigned_aca_ptc."
    )

    def formula(tax_unit, period, parameters):
        return tax_unit("md_premium_assistance", period) * tax_unit(
            "effective_takes_up_aca", period
        )
