from policyengine_us.model_api import *


class mo_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Missouri TANF gross unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-10/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-45/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-22/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-05/",
        "https://www.law.cornell.edu/regulations/missouri/13-CSR-40-2-310",
    )
    defined_for = StateCode.MO

    def formula(spm_unit, period, parameters):
        # Assistance unit members' income counts, and so does that of a parent
        # excluded for immigration status (DSS Manual 0210.005.10).
        person = spm_unit.members
        member = person("mo_tanf_is_income_budget_member", period)
        new_spouse = person("mo_tanf_new_spouse_income_and_assets_disregarded", period)
        p = parameters(period).gov.states.mo.dss.tanf.income.sources
        unearned = add(person, period, p.unearned)
        deemed = spm_unit("mo_tanf_deemed_stepparent_income", period)
        return spm_unit.sum(unearned * member * ~new_spouse) + deemed
