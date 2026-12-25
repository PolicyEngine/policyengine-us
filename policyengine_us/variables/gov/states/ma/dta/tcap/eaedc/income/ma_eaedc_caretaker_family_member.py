from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    adults_who_care_for,
    countable_income_with,
    lowest_in_unit,
    meets_status_rule,
    ward_siblings,
)


class ma_eaedc_caretaker_family_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of a Massachusetts EAEDC caretaker family, before reports"
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "The unrelated dependent children, their siblings and one caretaker. "
        "Nobody is a member when the home has no caretaker family."
    )
    # PDF pages 114-115
    reference = (
        "https://www.mass.gov/doc/chapter-703-nonfinancial-eligibility-0/download#page=114",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-310",  # (A)(5)
    )

    def formula(person, period, parameters):
        unit = person.spm_unit
        report = person("ma_eaedc_reported_assistance_unit_membership", period)
        # 703.700(C) leaves out a person on SSI or without an eligible status.
        can_join = ~person("is_ssi_eligible", period) & meets_status_rule(
            person, period
        )
        ward = person("ma_eaedc_eligible_dependent", period)
        custody = person("ma_eaedc_caretaker_custody_eligible", period)
        # An explicit EAEDC dependent input identifies an unrelated child
        # even when the relationship input is left at its default.
        tafdc_child = ~ward & person("ma_tafdc_eligible_dependent", period.this_year)
        children = (
            (ward | ward_siblings(person, period, ward)) & can_join & ~tafdc_child
        )
        caretaker = adults_who_care_for(person, period, parameters, ward)
        # Either spouse may be the caretaker. The other one deems income.
        income = countable_income_with(person, period, parameters, children) + person(
            "ma_eaedc_deemed_spouse_income", period
        )
        can_apply = caretaker & can_join & (report != report.possible_values.EXCLUDED)
        caretaker_applies = lowest_in_unit(person, can_apply, income) & ~unit.any(
            tafdc_child
        )
        # Every ward needs verified custody, even one who stays out of the unit.
        eligible = unit.any(ward) & ~unit.any(ward & ~custody) & unit.any(caretaker)
        return eligible & (children | caretaker_applies)
