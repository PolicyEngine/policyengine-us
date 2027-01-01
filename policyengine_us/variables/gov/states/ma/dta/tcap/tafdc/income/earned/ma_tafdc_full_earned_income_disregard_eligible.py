from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class ma_tafdc_full_earned_income_disregard_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Is eligible for the full earned income disregard under the Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC)"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-281",  # (A)
        # 2018 c. 154, Sections 55 and 113.
        "https://malegislature.gov/Laws/SessionLaws/Acts/2018/Chapter154",
    )
    defined_for = StateCode.MA

    # Legal onset: July 1, 2018. January 1 preserves the existing 2018+ annual
    # approximation; it does not establish January-June eligibility or a
    # six-month receipt/employment history. Earlier computed defaults do not
    # independently qualify the 2015-2016 rules.
    def formula_2018_01_01(person, period, parameters):
        p = parameters(
            period
        ).gov.states.ma.dta.tcap.tafdc.earned_income_disregard.full_disregard
        gross_income = person.spm_unit(
            "ma_tafdc_applicable_income_for_financial_eligibility",
            period,
            options=[ADD],
        )

        # The poverty level is for the household size under 106 CMR 704.305(B),
        # the filing unit. A teen parent's parents and their other dependents
        # are not in the teen parent's own unit (106 CMR 704.236 and
        # 704.320(B)(1)), so they are left out of its size in those months.
        # The size is averaged over the year's months; the guideline is linear
        # in size, so this averages the monthly guidelines.
        months_excluded = person(
            "ma_tafdc_excluded_from_teen_parent_unit", period, options=[ADD]
        )
        excluded_count = person.spm_unit.sum(months_excluded) / MONTHS_IN_YEAR
        unit_size = person.spm_unit("spm_unit_size", period) - excluded_count
        state_group = person.household("state_group_str", period)
        teen_parent_unit_fpg = fpg(unit_size, state_group, period, parameters)
        unit_fpg = where(
            excluded_count > 0,
            teen_parent_unit_fpg,
            person.spm_unit("spm_unit_fpg", period),
        )
        income_limit = unit_fpg * p.fpg_limit
        # 106 CMR 704.281(A): income that "does not exceed" 200% of the poverty
        # level qualifies, so the boundary is inclusive.
        months = person("ma_tafdc_full_disregard_months", period)
        return (gross_income <= income_limit) & (months != 0)
