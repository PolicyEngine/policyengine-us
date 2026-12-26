from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.hhs.cca._minor_parent_application import (
    adults_yearly_income,
    is_in_adults_care,
    is_within_fpg_limit,
)


class ia_cca_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Iowa CCA based on income"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=3"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.hhs.cca.income.fpl_rate
        countable_income = spm_unit("ia_cca_countable_income", period)
        # spm_unit_fpg is YEAR-defined; the bare monthly period auto-divides
        # it to a monthly poverty guideline, matching the monthly income.
        fpg = spm_unit("spm_unit_fpg", period)
        enrolled = spm_unit("ia_cca_enrolled", period)
        # The family standard rises if any eligible child receives
        # special-needs care. Iowa Code 237A.13(2)"a" sets the higher limit
        # "for children needing special needs care". If parent ids show who
        # applies, that child must be in care on the adults' application.
        person = spm_unit.members
        has_special_needs_child = where(
            spm_unit("ia_cca_minor_parent_is_known", period),
            spm_unit.any(
                is_in_adults_care(person, period)
                & person("is_disabled", period.this_year)
            ),
            spm_unit("ia_cca_has_special_needs_child", period),
        )

        initial_fpl_rate = where(
            has_special_needs_child,
            p.initial_special_needs,
            p.initial_basic,
        )
        # Already-enrolled families stay eligible up to the higher ongoing
        # CCA Exit limit (250% basic / 275% special-needs FPL).
        exit_fpl_rate = where(
            has_special_needs_child,
            p.exit_special_needs,
            p.exit_basic,
        )
        initial_limit = min_(fpg * initial_fpl_rate, spm_unit("ia_cca_smi", period))
        exit_limit = fpg * exit_fpl_rate
        # IAC 441-170.2(1)"a" sets three income tiers: initial (a(1),
        # min of 160%/200% FPL and 85% MFI), ongoing CCA Plus (a(2),
        # min of 225% FPL and 85% MFI), and ongoing CCA Exit (a(3),
        # 250%/275% FPL with no MFI cap). For ELIGIBILITY, enrolled families
        # are covered up to the higher a(3) CCA Exit ceiling (the 85% MFI cap
        # is correctly absent from a(3)); a family over the a(2) CCA Plus
        # ceiling is not ineligible — it moves to the CCA Exit tier. The a(2)
        # ceiling, including its 85% MFI cap, is applied where it has effect:
        # as the copay-mechanism dispatch boundary in ia_cca_in_exit_tier.
        income_limit = where(enrolled, exit_limit, initial_limit)
        # If parent ids show who applies, use the guideline in effect for
        # Iowa's July-to-June year and compare to the cent.
        within_fpg_limit = is_within_fpg_limit(
            spm_unit,
            period,
            parameters,
            adults_yearly_income(spm_unit, period, parameters),
            spm_unit("ia_cca_family_size", period),
            where(enrolled, exit_fpl_rate, initial_fpl_rate),
        )
        within_smi_limit = countable_income <= spm_unit("ia_cca_smi", period)
        return where(
            spm_unit("ia_cca_minor_parent_is_known", period),
            within_fpg_limit & (enrolled | within_smi_limit),
            countable_income <= income_limit,
        )
