from policyengine_us.model_api import *


def due_month_income(spm_unit, period, parameters, earnings, counted):
    """Income of the counted parents, from earnings after their deductions."""
    p = parameters(period).gov.states.de.dhss.tanf.income.deductions
    person = spm_unit.members
    mother = ~person("de_tanf_is_unborn_child_father", period)
    # DSSM 4004.2(4) allows care for an adult who receives TANF. The father
    # doesn't receive it in the due month, so only her care counts.
    incapable = person("is_incapable_of_self_care", period.this_year)
    most = p.dependent_care.calc(person("age_in_month", period))
    care = min_(person("care_expenses", period), most) * (mother & incapable)
    earned = max_(spm_unit.sum(counted * earnings - care), 0)
    other = spm_unit.sum(counted * person("de_tanf_gross_unearned_income", period))
    support = spm_unit.sum(counted * person("child_support_received", period))
    return earned + max_(other - min_(support, p.child_support), 0)


class de_tanf_mother_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Delaware TANF mother's budgetable income in the due month"
    definition_period = MONTH
    defined_for = "de_tanf_due_month_couple"
    reference = (
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=5",
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=6",
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=13",
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=18",
    )

    def formula(spm_unit, period, parameters):
        # DSSM 4010 and 4008.1.1, step 3: apply grant deductions to her wages.
        person = spm_unit.members
        return due_month_income(
            spm_unit,
            period,
            parameters,
            person("de_tanf_countable_earned_income_person", period),
            ~person("de_tanf_is_unborn_child_father", period),
        )
