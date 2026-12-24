from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class il_ipass_assist_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Illinois I-PASS Assist income eligible"
    reference = (
        "https://agency.illinoistollway.com/assist",
        "https://agency.illinoistollway.com/documents/d/guest/2026-05_ipass-assist-one-pager-english#page=1",
        "https://www.dhs.state.il.us/page.aspx?item=150431",
    )
    defined_for = "il_ipass_assist_residency_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.tollway.ipass_assist.eligibility
        # Apply the Tollway's published Illinois guideline table, including
        # its guideline vintage, to both residents and nonresident taxpayers.
        size = spm_unit("spm_unit_size", period)
        guideline = fpg(
            size, "CONTIGUOUS_US", period, parameters, year_lag=p.fpg_year_lag
        )
        # Income verified by Illinois Department of Revenue
        gross_income = add(spm_unit, period, ["irs_gross_income"])
        # Compared to the cent: a stored total can be a fraction of a cent off.
        return np.round(gross_income - guideline * p.fpg_limit, 2) <= 0
