from policyengine_us.model_api import *


class ga_tanf_gross_income_ceiling(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia TANF gross income ceiling"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28",
        "https://pamms.dhs.ga.gov/dfcs/tanf/appendix-a/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.financial_standards

        size = spm_unit("spm_unit_size", period)
        extra_members = max_(size - p.max_table_size, 0)
        # Appendix A sets a separate increment for the gross ceiling.
        # Apply the rate only to the standard of need for the table size.
        standard_of_need = spm_unit("ga_tanf_standard_of_need", period)
        table_need = standard_of_need - extra_members * p.standard_of_need.additional
        # Whole-dollar rounding is inferred from the published table.
        table_ceiling = np.floor(table_need * p.gross_income_ceiling_rate + 0.5)
        return table_ceiling + extra_members * p.gross_income_ceiling_additional
