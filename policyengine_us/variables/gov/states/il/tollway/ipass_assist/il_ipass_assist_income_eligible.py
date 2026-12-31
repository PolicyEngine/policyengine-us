from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.irs_gross_income import (
    own_gross_income,
)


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
        person = spm_unit.members
        stored = person("irs_gross_income", period)
        # Each stored amount can be a fraction of a cent off, and stored gross
        # income has rounded the sum of the sources again. Add the sources up
        # in 64 bits instead, unless gross income doesn't come from them.
        own = own_gross_income(person, period, parameters)
        exact = ~person("is_tax_unit_dependent", period) * own
        from_sources = unrelated_nonfiler(person, period) | (
            exact.astype(np.float32) == stored
        )
        # Round each person's sum to the cent, so that errors don't add up.
        gross_income = spm_unit.sum(np.round(where(from_sources, exact, stored), 2))
        # Income must not exceed the limit, compared in whole cents.
        limit = guideline * p.fpg_limit
        return np.round(gross_income * 100) <= np.round(limit * 100)
