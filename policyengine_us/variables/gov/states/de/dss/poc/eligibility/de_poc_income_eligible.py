from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class de_poc_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Delaware Purchase of Care based on income"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = (
        "https://regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/11003.shtml",
        "https://legis.delaware.gov/SessionLaws/Chapter/GetPdfDocument?fileAttachmentId=657814#page=184",
        "https://dhss.delaware.gov/dss/division-of-social-services/child-care-assistance/",
        "https://www.ecfr.gov/current/title-45/section-98.20#p-98.20(a)(2)(i)",
        "https://www.ecfr.gov/current/title-45/section-98.21#p-98.21(a)(1)(i)",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.de.dss.poc.income
        countable_income = spm_unit("de_poc_countable_income", period)
        enrolled = spm_unit("de_poc_enrolled", period)
        fpl_rate = where(
            enrolled, p.fpl_rate.redetermination, p.fpl_rate.initial_eligibility
        )
        fpl_limit = spm_unit("spm_unit_fpg", period) * fpl_rate
        smi_limit = spm_unit("hhs_smi", period) * p.smi_rate
        return countable_income <= min_(fpl_limit, smi_limit)

    def formula_2026_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.de.dss.poc.income
        countable_income = spm_unit("de_poc_countable_income", period)
        size = spm_unit("spm_unit_size", period.this_year)

        # The October income table uses the poverty guidelines for that year
        # through September. Round the base and per-person increment separately.
        year_lag = int(period.start.month < p.fpg.update_month)
        guideline_year = period.this_year.offset(-year_lag)
        table_size = min_(size, p.fpg.table_size)
        extra_people = max_(size - p.fpg.table_size, 0)
        state_group = spm_unit.household("state_group_str", period.this_year)
        annual_guideline = fpg(table_size, state_group, guideline_year, parameters)
        annual_increment = parameters(guideline_year).gov.hhs.fpg.additional_person[
            state_group
        ]
        monthly_guideline = np.ceil(annual_guideline / MONTHS_IN_YEAR)
        monthly_guideline += extra_people * np.ceil(annual_increment / MONTHS_IN_YEAR)
        enrolled = spm_unit("de_poc_enrolled", period)
        at_redetermination = spm_unit("de_poc_at_redetermination", period)
        fpl_rate = where(
            at_redetermination,
            p.fpl_rate.redetermination,
            p.fpl_rate.initial_eligibility,
        )
        fpl_limit = np.floor(monthly_guideline * fpl_rate + 0.5)

        state = spm_unit.household("state_code_str", period.this_year)
        monthly_smi = smi(size, state, period, parameters) / MONTHS_IN_YEAR
        # Compare against the federal SMI ceiling at each stage without rounding.
        smi_limit = monthly_smi * p.smi_rate
        during_authorization = enrolled & ~at_redetermination
        income_limit = where(
            during_authorization, smi_limit, min_(fpl_limit, smi_limit)
        )
        # Recover monthly cents after float32 storage and annual-to-monthly
        # conversion. Keep fractional cents in the ceiling (e.g. 12,651.196).
        income_cents = np.rint(countable_income.astype(np.float64) * 100)
        limit_cents = np.round(income_limit * 100, 8)
        return income_cents <= limit_cents
