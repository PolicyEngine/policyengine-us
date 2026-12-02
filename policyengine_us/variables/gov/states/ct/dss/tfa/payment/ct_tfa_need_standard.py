from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class ct_tfa_need_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Connecticut Temporary Family Assistance (TFA) standard of need"
    unit = USD
    definition_period = MONTH
    reference = (
        # PDF pages 10, 12
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/state-plans-and-federal-reports/tanf-state-plan/ct-tanf-state-plan-2024---2026---41524-amendment.pdf#page=10",
        # UPM § 8562.15(A)(6), page 3
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm8---special-programs-saga-jobs-first-program/8562_15.doc?rev=75fa0c41dc154be4ace51eeeabc5f506",
    )
    defined_for = StateCode.CT

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ct.dss.tfa.payment
        if p.regional_in_effect:
            size = spm_unit("spm_unit_size", period.this_year)
            standards = p.regional_need_standard
            # Use the last published row for units larger than the table.
            index = np.clip(size, 1, len(standards.region_a)) - 1
            region = spm_unit.household("ct_tfa_region", period)
            return select(
                [
                    region == region.possible_values.REGION_A,
                    region == region.possible_values.REGION_C,
                ],
                [
                    np.asarray(standards.region_a)[index],
                    np.asarray(standards.region_c)[index],
                ],
                default=np.asarray(standards.region_b)[index],
            )

        if p.standards_update_month:
            size = spm_unit("spm_unit_size", period.this_year)
            state_group = spm_unit.household("state_group_str", period.this_year)
            annual_fpg = fpg(
                size,
                state_group,
                period,
                parameters,
                year_lag=period.start.month < p.standards_update_month,
            )
            monthly_fpg = np.ceil(annual_fpg / MONTHS_IN_YEAR)
            # Remove floating-point noise at exact whole-dollar amounts.
            return np.ceil(np.round(p.need_standard_rate * monthly_fpg, 6))

        return p.need_standard_rate * spm_unit("tanf_fpg", period)
