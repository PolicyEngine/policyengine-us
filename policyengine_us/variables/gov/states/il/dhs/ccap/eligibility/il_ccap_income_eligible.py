from policyengine_us.model_api import *


class il_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Illinois Child Care Assistance Program (CCAP) due to income"
    definition_period = MONTH
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-113publ186/pdf/PLAW-113publ186.pdf#page=30",
        "https://www.dhs.state.il.us/page.aspx?item=173299",
        "https://www.dhs.state.il.us/page.aspx?item=178315",
        "https://www.dhs.state.il.us/page.aspx?item=10568",
        "https://www.dhs.state.il.us/page.aspx?item=118832",
        "https://www.illinois.gov/content/dam/soi/en/web/illinois/iisnewsattachments/20670-pritzker-administration-announces-expanded-child-care-assistance-program.pdf#page=1",
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.dhs.ccap.income.income_limit
        countable_income = spm_unit("il_ccap_countable_income", period)
        enrolled_in_ccap = spm_unit("il_ccap_enrolled", period)
        initial_rate = p.new_applicants_rate
        if p.initial_2019.in_effect:
            initial_rate = p.initial_2019.rate
        if p.published_limits.in_effect:
            fpg = spm_unit("il_ccap_fpg", period)
            smi = spm_unit("il_ccap_smi", period)
            continuing_income_limit = where(
                p.smi_rate > 0,
                p.smi_rate * smi,
                p.redetermination_rate * fpg,
            )
        else:
            fpg = spm_unit("spm_unit_fpg", period)
            smi = spm_unit("hhs_smi", period)
            continuing_income_limit = max_(
                p.smi_rate * smi,
                p.redetermination_rate * fpg,
            )
        income_limit = where(
            enrolled_in_ccap,
            continuing_income_limit,
            initial_rate * fpg,
        )
        if p.published_limits.in_effect:
            income_limit = np.floor(income_limit + 0.5)
            # Apply the federal applicant ceiling after rounding the Illinois
            # schedule so rounding cannot admit income above 85% of SMI.
            federal_limit = parameters(period).gov.hhs.ccdf.income_limit_smi * smi
            income_limit = where(
                enrolled_in_ccap, income_limit, min_(income_limit, federal_limit)
            )
        return countable_income <= income_limit
