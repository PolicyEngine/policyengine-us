from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.ma.dta.tcap.tafdc.income.deemed.ma_tafdc_teen_parent_own_unit import (
    teen_parent_choice,
)


def care_payers(person, period):
    # Core pads the other families with False when one family names a payer.
    name = "ma_tafdc_dependent_care_payer"
    payer = person(name, period)
    supplied = reported(person, name, period)
    if supplied.any():
        payer = where(
            person.spm_unit.any(supplied),
            payer,
            default_care_payer(person, period),
        )
    return (
        payer
        & person("ma_tafdc_assistance_unit_member", period)
        & ~person("ma_tafdc_excluded_from_teen_parent_unit", period)
    )


class ma_tafdc_dependent_care_payer(Variable):
    value_type = bool
    entity = Person
    label = "Pays the dependent care expenses for the Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) dependent care deduction"
    definition_period = MONTH
    # An input for a year names the payer in each of its months.
    set_input = set_input_dispatch_by_period
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-275",  # (A), (B)(3)
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/%21SSL%21/WebHelp/TAFDC/Employment/Emp_DepCareExTAFDC.htm",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-320",
    )
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        return default_care_payer(person, period)


def default_care_payer(person, period):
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
    # chosen each month from the members in that month's unit, so in a year
    # the arrangement changes, the deduction follows the month's unit.
    year = period.this_year
    excluded = person("ma_tafdc_excluded_from_teen_parent_unit", period)
    units = person.spm_unit.reference_entity
    own_unit_teen_parent = person(
        "ma_tafdc_teen_parent_living_with_parents", year
    ) & units.project(teen_parent_choice(units, period))
    head_or_spouse = person("is_tax_unit_head_or_spouse", year)
    candidate = (head_or_spouse | own_unit_teen_parent) & ~excluded
    earnings = person("ma_tcap_gross_earned_income", period) - person(
        "ma_tcap_roomer_and_boarder_income", period
    )
    # An unrelated child outside the unit cannot be the payer either.
    candidate = candidate & person("ma_tafdc_assistance_unit_member", period)
    rank = person.get_rank(person.spm_unit, -earnings, candidate)
    return candidate & (rank == 0)
