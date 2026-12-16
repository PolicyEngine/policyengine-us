from policyengine_us.model_api import *


class ma_tafdc_payment_standard(Variable):
    value_type = float
    unit = USD
    entity = SPMUnit
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) payment standard"
    definition_period = MONTH
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXVII/Chapter118/Section1",
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=50",
        "https://www.mass.gov/TAFDCPayments",
    )
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        in_public_housing = spm_unit.household("is_in_public_housing", period)
        eligibility = parameters(period).gov.states.ma.dta.tcap.tafdc.eligibility
        person = spm_unit.members
        # Pregnancy can qualify a parent without extending dependent child status.
        age_limit = eligibility.age_limit
        student = person("is_in_secondary_school", period)
        child = person("age", period) < where(
            student, age_limit.student_dependent, age_limit.dependent
        )
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        related = person("ma_tafdc_caretaker_relationship_eligible", period)
        unrelated_children = spm_unit.sum(child & ~head_or_spouse & ~related)
        spm_size = spm_unit("spm_unit_size", period)
        unit_size = (
            where(spm_size > 0, spm_size, spm_unit.nb_persons()) - unrelated_children
        )
        p = eligibility.income_limit
        capped_unit_size = min_(unit_size, p.max_unit_size)
        additional_people_in_unit = max_(0, unit_size - p.max_unit_size)
        # Calculate the base income limit for non-teen parents
        ps_non_teen_parent = where(
            in_public_housing,
            p.base.public_housing.calc(capped_unit_size),
            p.base.private_housing.calc(capped_unit_size),
        )
        additional_person_ps = p.additional_person * additional_people_in_unit
        return ps_non_teen_parent + additional_person_ps
