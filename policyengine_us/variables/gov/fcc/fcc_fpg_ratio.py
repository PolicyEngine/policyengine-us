from policyengine_us.model_api import *


class fcc_fpg_ratio(Variable):
    value_type = float
    entity = SPMUnit
    label = "Federal poverty ratio per FCC"
    documentation = (
        "SPM unit's ratio of IRS gross income to their federal poverty guideline"
    )
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/CFR-2022-title47-vol3/pdf/CFR-2022-title47-vol3-sec54-400.pdf"
    unit = "/1"

    def formula(spm_unit, period, parameters):
        # 47 CFR 54.400(f) counts the gross income of every household member.
        # irs_gross_income is zero for tax unit dependents unless supplied, so
        # use their own gross income there, including the taxable part of
        # their Social Security.
        person = spm_unit.members
        gross_income = person("irs_gross_income", period)
        use_dependent_income = person("is_tax_unit_dependent", period) & (
            gross_income == 0
        )
        income = where(
            use_dependent_income,
            person("dependent_gross_income", period),
            gross_income,
        )
        return spm_unit.sum(income) / spm_unit("spm_unit_fpg", period)
