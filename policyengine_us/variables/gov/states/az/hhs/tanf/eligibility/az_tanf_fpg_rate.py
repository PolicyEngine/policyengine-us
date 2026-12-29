from policyengine_us.model_api import *


class az_tanf_fpg_rate(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arizona TANF needy family FPG rate"
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
        # Retain the historical proxy through 2014. The application checks
        # require earnings and care inputs with incomplete coverage before 2015.
        p = parameters(period).gov.states.az.hhs.tanf.income.fpg_limit

        person = spm_unit.members
        # Use period.this_year for YEAR-defined demographic variables
        is_head = person("is_tax_unit_head", period.this_year)
        # Use is_parent which checks own_children_in_household > 0
        is_parent = person("is_parent", period.this_year)
        is_child = person("is_child", period.this_year)

        # Check if head is a parent (has own children in household)
        head_is_parent = spm_unit.any(is_head & is_parent)
        # Check if there are children in the unit
        has_children = spm_unit.any(is_child)

        # Non-parent relative caretaker: head is NOT a parent but unit HAS children
        is_non_parent_relative_case = ~head_is_parent & has_children

        return where(is_non_parent_relative_case, p.non_parent, p.base)

    def formula_2015_01_01(spm_unit, period, parameters):
        # A.R.S. § 46-292(P)(2) reserves 130% for child-only requests.
        p = parameters(period).gov.states.az.hhs.tanf.income.fpg_limit
        # A child-only request counts even when support or care cannot be
        # allocated. A placement alone follows the existing application rules.
        child_only = spm_unit("az_tanf_child_only_application", period) | spm_unit.any(
            spm_unit.members("az_tanf_child_only_applicant", period)
        )
        return where(child_only, p.non_parent, p.base)
