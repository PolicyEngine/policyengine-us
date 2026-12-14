from policyengine_us.model_api import *


class ga_tanf_gross_income_ceiling(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia TANF gross income ceiling"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1525/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/appendix-a/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.financial_standards

        # Gross income ceiling is 185% of the Standard of Need
        # per Ga. Comp. R. & Regs. 290-2-28-.02(j)
        standard_of_need = spm_unit("ga_tanf_standard_of_need", period)
        # Appendix A publishes the ceiling in whole dollars ($784 for a unit
        # of three, where 185% of $424 is $784.40). Rounding to the nearest
        # dollar reproduces every amount it prints; the rounding is inferred
        # from that table.
        return np.floor(standard_of_need * p.gross_income_ceiling_rate + 0.5)
