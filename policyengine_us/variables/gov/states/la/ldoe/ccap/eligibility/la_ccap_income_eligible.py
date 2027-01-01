from policyengine_us.model_api import *


class la_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Louisiana CCAP income eligible"
    reference = (
        "https://www.doa.la.gov/media/043btqeh/28v165.docx",
        "https://www.ecfr.gov/current/title-45/section-98.20#p-98.20(a)(2)(i)",
        "https://www.louisianabelieves.com/docs/default-source/early-childhood/ccap-sliding-fee-scale.pdf",
    )
    defined_for = StateCode.LA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.la.ldoe.ccap
        income = spm_unit("la_ccap_countable_income", period)
        monthly_smi = spm_unit("la_ccap_smi", period)
        # Section 509.A.3 sets the limit at application. During certification,
        # section 517.B.1 uses the continuing limit. LDOE prints whole dollars.
        year = period.this_year
        enrolled = add(spm_unit, year, ["is_enrolled_in_ccdf"]) > 0
        initial = np.round(p.income.limit * monthly_smi)
        continuing = np.round(p.income.continuing_limit * monthly_smi)
        return income <= where(enrolled, continuing, initial)
