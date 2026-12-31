from policyengine_us.model_api import *


class ga_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Georgia TANF due to resources"
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28",
        "https://pamms.dhs.ga.gov/dfcs/tanf/appendix-a/",
        "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=245",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.resources
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year).astype(
            np.float64
        )
        vehicle_equity = spm_unit("ga_tanf_vehicle_equity", period)
        disregarded = max_(spm_unit("ga_tanf_disregarded_vehicle_equity", period), 0)
        exempt_equity = max_(spm_unit("ga_tanf_exempt_vehicle_equity", period), 0)
        ordinary_equity = max_(
            spm_unit("ga_tanf_largest_ordinary_vehicle_equity", period), 0
        )
        work_equity = max_(spm_unit("ga_tanf_largest_work_vehicle_equity", period), 0)
        exclusion = where(
            spm_unit("ga_tanf_has_work_vehicle", period),
            min_(work_equity, p.work_vehicle_equity_exclusion),
            min_(ordinary_equity, p.vehicle_equity_exclusion),
        )
        countable_vehicle_equity = max_(
            vehicle_equity - disregarded - exempt_equity - exclusion, 0
        )
        countable_resources = max_(cash_assets, 0) + countable_vehicle_equity
        return np.round(countable_resources, 2) <= p.limit
