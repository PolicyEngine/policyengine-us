from policyengine_us.model_api import *


class ma_part_c_gross_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA Part C gross income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.mass.gov/info-details/mass-general-laws-c62-ss-2",  # (b)(3)
        "https://taxsim.nber.org/historical_state_tax_forms/MA/2023/dor-2023-inc-form1-instructions.pdf#page=27",
    )
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        # Long-term amounts on Massachusetts Schedule D
        ltcg = tax_unit("ma_long_term_capital_gains", period)
        part_a_net_gain = tax_unit("ma_part_a_net_capital_gains", period)
        # Schedule B line 22 applies Part A losses left after Part A gains.
        return max_(0, ltcg + min_(0, part_a_net_gain))
