from policyengine_us.model_api import *


class ma_tafdc_dependent_care_payer(Variable):
    value_type = bool
    entity = Person
    label = "Pays the dependent care expenses for the Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) dependent care deduction"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-275",  # (A), (B)(3)
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/%21SSL%21/WebHelp/TAFDC/Employment/Emp_DepCareExTAFDC.htm",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-320",
    )
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        # Per 106 CMR 704.275(A), an employed applicant or client receives
        # the deduction for the expenditure on care, and DTA's BEACON help
        # applies it as a deduction for the client incurring the expense.
        # The SPM unit's care expenses do not record who pays them, so the
        # payer is the head or spouse with the highest gross earnings (the
        # first such member when earnings are equal). Set this variable to
        # name the member who pays. Per 106 CMR 704.275(B)(3), the deduction
        # is not applied to income from a renter, roomer, or boarder, so the
        # ranking leaves that income out.
        # When a teen parent living with their parents has their own assistance
        # unit (106 CMR 704.320(B)(1)), the parents and their other dependents
        # are not in it, so they cannot receive the deduction, and the teen
        # parent, often a dependent on a parent's return, can. The payer is
        # chosen for the year from members in the unit in every month, so a
        # member left out of it in any month is not chosen.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        months_excluded = person(
            "ma_tafdc_excluded_from_teen_parent_unit", period, options=[ADD]
        )
        own_unit_months = person.spm_unit(
            "ma_tafdc_teen_parent_own_unit", period, options=[ADD]
        )
        own_unit_teen_parent = person(
            "ma_tafdc_teen_parent_living_with_parents", period
        ) & (own_unit_months > 0)
        candidate = (head_or_spouse | own_unit_teen_parent) & (months_excluded == 0)
        earnings = person("ma_tcap_gross_earned_income", period) - person(
            "ma_tcap_roomer_and_boarder_income", period
        )
        rank = person.get_rank(person.spm_unit, -earnings, candidate)
        return candidate & (rank == 0)
