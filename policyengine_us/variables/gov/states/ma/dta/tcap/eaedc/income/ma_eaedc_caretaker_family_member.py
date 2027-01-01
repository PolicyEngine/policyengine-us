from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    adults_who_care_for,
    children_in_home,
    meets_custody_rule,
    countable_income_with,
    lowest_in_unit,
    meets_status_rule,
)


class ma_eaedc_caretaker_family_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of a Massachusetts EAEDC caretaker family, before reports"
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "The unrelated dependent children, their siblings and one caretaker, "
        "when they qualify as a caretaker family. Nobody is a member when "
        "another child in the home passes TAFDC's age, relationship and tax "
        "dependent tests, even if income rules out a TAFDC grant. Nor is "
        "anybody when a ward fails the custody test or when no ward can join. "
        "The caretaker can be the only member when every ward and sibling "
        "gets SSI. A caretaker is counted unless reported as excluded."
    )
    # PDF pages 114-115
    reference = (
        "https://www.mass.gov/doc/chapter-703-nonfinancial-eligibility-0/download#page=114",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-310",  # (A)(5)
    )

    def formula(person, period, parameters):
        unit = person.spm_unit
        ward, children, tafdc_child = children_in_home(person, period)
        # 703.700(C) leaves out a person on SSI or without an eligible status.
        ssi = person("is_ssi_eligible", period)
        can_join = ~ssi & meets_status_rule(person, period)
        child_joins = children & can_join

        caretaker = adults_who_care_for(person, period, parameters, ward)
        report = person("ma_eaedc_reported_assistance_unit_membership", period)
        can_apply = caretaker & can_join & (report != report.possible_values.EXCLUDED)
        # Either spouse may be the caretaker. The other one deems income.
        income = countable_income_with(
            person, period, parameters, child_joins
        ) + person("ma_eaedc_deemed_spouse_income", period)
        caretaker_joins = lowest_in_unit(person, can_apply, income, unit)

        # Every ward must pass the custody test, even one who stays out of the unit.
        custody = meets_custody_rule(person, period)
        custody_shown = ~unit.any(ward & ~custody)
        # 703.700(C): "There must be at least one dependent child in an
        # assistance unit unless all the dependent children and siblings or
        # half-siblings living in the same home are eligible for and/or
        # receiving SSI."
        child_test = unit.any(ward & can_join) | ~unit.any(children & ~ssi)
        qualifies = (
            unit.any(caretaker) & custody_shown & child_test & ~unit.any(tafdc_child)
        )
        return qualifies & (child_joins | caretaker_joins)
