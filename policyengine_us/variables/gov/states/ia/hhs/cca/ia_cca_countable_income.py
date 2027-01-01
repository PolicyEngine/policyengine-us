from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.hhs.cca._minor_parent_application import (
    adults_yearly_income,
    monthly_wages,
)


class ia_cca_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Iowa CCA countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.IA
    documentation = """
    From January 2027, Iowa counts a minor's earnings if the minor is the
    parent on the application, which is the parent of the child in care. If
    parent ids show whose child is in care, a minor parent's own application
    is in ia_cca_minor_parent_benefit and no minor's earnings count here.
    Without ids, the model counts the earnings of anyone with their own child
    in the household, whoever is in care. The income of an adult who lives with
    the family but isn't in it doesn't count (ia_cca_outside_family). If the
    model follows the family that the entries show (ia_cca_uses_family_rules),
    the wages of an unmarried child within the ages of the rule don't count,
    even if that child heads a tax unit. In other homes the model incorrectly
    counts the wages of such a child who heads a tax unit. The model
    incorrectly leaves out the wages
    of a minor who applies for a child who isn't entered as theirs, and of a
    married minor who isn't entered as a tax unit head or spouse.

    Four weekly or two biweekly paychecks count as a month's wages
    (ia_cca_employment_pay_frequency). Iowa counts other weekly and biweekly
    income the same way. The model incorrectly counts a twelfth of the year
    for it. Without that entry, wages count as weekly pay from July 2022
    through June 2024, which is wrong for pay once or twice a month, and as a
    twelfth of the year in other months, which is wrong for weekly and
    biweekly pay.
    """
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=4",
        "https://hhs.iowa.gov/media/3816/download#page=64",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.hhs.cca.income
        person = spm_unit.members
        # A married 17-year-old is of full age under Iowa Code 599.1.
        # The model recognizes this only for a tax unit head or spouse.
        # Without parent ids we cannot observe who applies, so we treat
        # anyone with their own child in the household as applying.
        age = np.floor(person("age", period.this_year))
        is_full_time_student = person("is_full_time_student", period.this_year)
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        is_parent = person("is_parent", period.this_year)
        parent_exception = p.count_minor_parent_earnings & is_parent
        excluded_minor = ~(is_head_or_spouse | parent_exception) & (
            (age <= p.minor_earnings_age)
            | ((age <= p.minor_student_age) & is_full_time_student)
        )
        wage_income = monthly_wages(person, period, parameters)
        # A net loss in self-employment income cannot offset other earned or
        # unearned income (IAC 441-170.2(1)"c"(1)), so the per-person
        # self-employment total is floored at zero.
        self_employment = add(
            person, period, p.countable_income.self_employment_sources
        )
        earned_per_person = wage_income + max_(self_employment, 0)
        counted_earned = spm_unit.sum(earned_per_person * ~excluded_minor)
        unearned_income = add(spm_unit, period, p.countable_income.unearned_sources)
        return where(
            spm_unit("ia_cca_uses_family_rules", period),
            adults_yearly_income(spm_unit, period, parameters) / MONTHS_IN_YEAR,
            counted_earned + unearned_income,
        )
