from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class wi_shares_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Wisconsin Shares income eligible"
    definition_period = MONTH
    defined_for = StateCode.WI
    reference = (
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=57",
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=58",
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/III/155/1m/c",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wi.dcf.shares.income.limit
        countable_income = spm_unit("wi_shares_countable_income", period)
        enrolled = spm_unit("is_wi_shares_enrolled", period)
        # New applicants (and assistance groups closed for more than one
        # calendar month) are tested against 200% of the federal poverty
        # guideline (Section 6.1.1); enrolled assistance groups remain
        # eligible until income exceeds 85% of the state median income
        # (Section 6.1.2). Both monthly limits use the assistance group size.
        monthly_fpg = spm_unit("wi_shares_group_fpg", period)
        monthly_smi = spm_unit("hhs_smi", period)
        outside = spm_unit.sum(spm_unit.members("wi_shares_is_outside_group", period))
        if np.any(outside):
            year = period.this_year
            size = max_(spm_unit("spm_unit_size", year) - outside, 1)
            state_code = spm_unit.household("state_code_str", year)
            group_smi = smi(size, state_code, year, parameters) / MONTHS_IN_YEAR
            monthly_smi = where(outside > 0, group_smi, monthly_smi)
        # Sections 6.1.1 and 6.1.2 publish whole-dollar monthly limits.
        # Keep the family's income unrounded for the inclusive comparison.
        initial_limit = np.floor(monthly_fpg * p.initial_fpg_rate + 0.5)
        ongoing_limit = np.floor(monthly_smi * p.ongoing_smi_rate + 0.5)
        income_limit = where(enrolled, ongoing_limit, initial_limit)
        return countable_income <= income_limit
