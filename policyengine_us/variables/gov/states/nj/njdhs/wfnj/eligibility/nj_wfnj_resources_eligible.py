from policyengine_us.model_api import *


class nj_wfnj_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Jersey WFNJ resources eligible"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-90-3-20"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nj.njdhs.wfnj.resources
        resources = spm_unit("spm_unit_cash_assets", period.this_year)
        person = spm_unit.members
        out = person("nj_wfnj_other_adult", period) & person.spm_unit(
            "nj_wfnj_family_settled", period
        )
        if np.any(out):
            year = period.this_year
            # Round each holding before summing so a cent at the limit counts.
            cents = person.filled_array(0.0).astype(np.float64)
            for name in ("bank_account_assets", "stock_assets", "bond_assets"):
                cents += np.round(person(name, year).astype(np.float64) * 100)
            if has_input_for_period(spm_unit.simulation, "spm_unit_cash_assets", year):
                # An undivided total stays in full if no holdings are identified.
                total = np.round(resources.astype(np.float64) * 100)
                remaining = total - spm_unit.sum(cents * out)
            else:
                remaining = spm_unit.sum(cents * ~out)
            resources = where(spm_unit.any(out), remaining / 100, resources)
        return resources <= p.limit
