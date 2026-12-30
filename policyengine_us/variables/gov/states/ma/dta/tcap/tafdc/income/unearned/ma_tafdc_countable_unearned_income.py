from policyengine_us.model_api import *


class ma_tafdc_countable_unearned_income(Variable):
    value_type = float
    unit = USD
    entity = SPMUnit
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) countable unearned income"
    definition_period = MONTH
    reference = (
        "https://www.masslegalservices.org/content/62-what-income-counted",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-236",
        "https://www.masslegalservices.org/content/68-how-grandparent-income-counted-towards-baby-parent-under-18",
    )
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        # Per 106 CMR 704.236, when a teen parent has their own assistance unit,
        # the income of the teen parent's parents above 200% of the poverty level
        # is deemed to the teen parent's filing unit, as unearned income, instead
        # of their income being counted directly.
        # An unrelated child isn't in the unit (106 CMR 704.305(A)(1)), nor are the
        # people whom a teen parent's own unit leaves out (704.236).
        in_unit = person("ma_tafdc_assistance_unit_member", period) & ~person(
            "ma_tafdc_excluded_from_teen_parent_unit", period
        )
        total_unearned_income = spm_unit.sum(
            person("ma_tcap_gross_unearned_income", period) * in_unit
        )
        child_support_deduction = spm_unit.sum(
            person("ma_tafdc_child_support_deduction", period) * in_unit
        )
        deemed_income = spm_unit("ma_tafdc_teen_parent_deemed_income", period)
        return max_(0, total_unearned_income - child_support_deduction) + deemed_income
