from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import (
    is_enrolled,
)


class ks_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Kansas CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = (
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm7540.htm",
        "https://content.dcf.ks.gov/ees/KEESM/Appendix/F-1MonthlyFamilyIncomeandFamilyShareDeductionSchedule.pdf",
        "https://content.dcf.ks.gov/ees/keesm/implem_memo/2021_07_01_increaseto250percentnofs.html",
    )

    def formula(spm_unit, period, parameters):
        # The F-1 income limit is 85% of monthly SMI, rounded to whole dollars.
        p = parameters(period).gov.states.ks.dcf.ccap.family_share
        income = spm_unit("ks_ccap_countable_income", period)
        size = spm_unit("ks_ccap_family_size", period)
        state = spm_unit.household("state_code_str", period.this_year)
        # CCAP requires a child, so the schedule starts at a family of 2;
        # families larger than the F-1 maximum use the largest column's values.
        capped_size = min_(size, p.max_family_size)
        # Use the SMI release adopted by the F-1 schedule for this benefit month.
        if p.smi_release_year:
            # Project each spring schedule using the preceding October release.
            projected_year = period.start.year - (
                period.start.month < p.projection_month
            )
            smi_year = max_(p.smi_release_year, projected_year - 1)
        else:
            smi_year = period.start.year - (period.start.month < 10)
        smi_instant = f"{smi_year}-10-01"
        annual_smi = smi(capped_size, state, smi_instant, parameters)
        income_limit = np.floor(
            p.smi_income_limit_rate * annual_smi / MONTHS_IN_YEAR + 0.5
        )
        # Round to cents in float64 to absorb float32 representation error
        # at the inclusive F-1 income limit.
        income_eligible = np.round(income.astype(np.float64), 2) <= income_limit
        # KEESM 7540: a family need not demonstrate financial need (the income
        # test) when someone in the household is a TANF recipient.
        is_tanf = is_enrolled(spm_unit, period)
        return is_tanf | income_eligible
