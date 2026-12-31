from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


def payment_standards_by_month(spm_unit, period):
    """The family's payment standard in each month of the year, as a yearly amount."""
    standard = spm_unit.household("pha_payment_standard", period)
    # An entered standard holds all year, even one equal to a DCA schedule's total.
    if has_input_for_period(spm_unit.simulation, "pha_payment_standard", period):
        return [standard] * MONTHS_IN_YEAR
    dca_standard = spm_unit.household("ga_dca_payment_standard", period)
    # Georgia DCA's rates can differ by month and by family. Every other
    # standard holds all year.
    uses_dca_schedule = (dca_standard > 0) & (standard == dca_standard)
    return [
        where(
            uses_dca_schedule,
            spm_unit("ga_dca_family_payment_standard", month) * MONTHS_IN_YEAR,
            standard,
        )
        for month in period.get_subperiods(MONTH)
    ]


class hud_max_subsidy(Variable):
    value_type = float
    entity = SPMUnit
    label = "HUD max subsidy"
    unit = USD
    documentation = "Max subsidy for HUD programs"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1437a/",
        "https://www.law.cornell.edu/cfr/text/24/982.505#b",
    )

    def formula(spm_unit, period, parameters):
        ttp = spm_unit("hud_ttp", period)
        # 24 CFR 982.505(b) sets the payment by the month, so a month with a
        # standard below the tenant payment does not reduce the other months.
        subsidies = [
            max_(0, standard - ttp)
            for standard in payment_standards_by_month(spm_unit, period)
        ]
        return np.mean(subsidies, axis=0, dtype=float)
