from policyengine_us.model_api import *


class ga_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Georgia TANF due to resources"
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28-.13",
        "https://pamms.dhs.ga.gov/dfcs/tanf/appendix-a/",
        "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=245",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.resources
        limit = p.limit
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year)
        vehicle_equity = spm_unit.household(
            "household_vehicles_equity", period.this_year
        )
        # Apply the ordinary vehicle exclusion once to total household equity.
        # The input has no vehicle-use details for exemptions or other exclusions.
        countable_vehicle_equity = max_(vehicle_equity - p.vehicle_equity_exclusion, 0)
        countable_resources = cash_assets + countable_vehicle_equity
        return np.round(countable_resources.astype(np.float64), 2) <= limit
