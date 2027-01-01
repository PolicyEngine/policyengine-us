from policyengine_us.model_api import *


class assigned_wa_cascade_care_savings(Variable):
    value_type = float
    entity = TaxUnit
    label = "Assigned Washington Cascade Care Savings"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/rcw/default.aspx?cite=43.71.110",
        # Final PY2026 policy, Section 4(1)(d).
        "https://www.wahbexchange.org/content/dam/wahbe-assets/materials/collateral/cc/FinalPY2026CascadeCareSavingsPolicy_Combined.pdf#page=11",
        # Final PY2027 policy, Section 4(1)(d).
        "https://www.wahbexchange.org/content/dam/materials/communications/policy/2026/Final_PY_2027_Cascade_Care_Savings_Policy.pdf#page=3",
    )
    documentation = (
        "Cascade Care Savings for a tax unit that takes up Marketplace "
        "coverage, and zero otherwise. RCW 43.71.110(4)(a)(iii) requires a "
        "person to be enrolled in a silver or gold standard plan. Take-up is "
        "effective_takes_up_aca, as in assigned_aca_ptc, for members with and "
        "without federal subsidies: Section 4(1)(d) of the exchange's policy "
        "asks both to enroll. When selected_marketplace_plan_category is "
        "BRONZE, the member formulas exclude the enrollee unless one of two "
        "exceptions applies. The policy "
        "covers any exchange plan for some American Indian and Alaska Native "
        "enrollees (PY2026 Section 3(15), PY2027 Section 4(2)(b)) and, from "
        "2027, a bronze plan for members without federal subsidies (PY2027 "
        "Section 4(2)(c))."
    )

    def formula(tax_unit, period, parameters):
        return tax_unit("wa_cascade_care_savings", period) * tax_unit(
            "effective_takes_up_aca", period
        )
