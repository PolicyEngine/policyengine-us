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
        # irs_gross_income leaves out tax unit dependents, so add theirs.
        person = spm_unit.members
        sources = parameters(period).gov.irs.gross_income.sources
        dependent_income = sum(
            max_(0, add(person, period, [source])) for source in sources
        )
        is_dependent = person("is_tax_unit_dependent", period)
        income = person("irs_gross_income", period) + is_dependent * dependent_income
        return spm_unit.sum(income) / spm_unit("spm_unit_fpg", period)
