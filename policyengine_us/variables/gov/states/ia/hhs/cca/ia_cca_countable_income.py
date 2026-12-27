from policyengine_us.model_api import *


class ia_cca_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Iowa CCA countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.IA
    documentation = """
    From January 2027, Iowa counts a minor's earnings if the minor is the
    parent on the application. The model cannot identify the applicant, so
    it assumes anyone with their own child in the household applies. For the
    teen's own wages, this works when a teen applies for their baby. If the
    teen's parents apply for a younger sibling, the model incorrectly counts
    the teen's wages. It incorrectly leaves out the wages of a minor who
    applies for a child who isn't entered as theirs, and of a married minor
    who isn't entered as a tax unit head or spouse.
    """
    reference = "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=4"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.hhs.cca.income
        person = spm_unit.members
        # A married 17-year-old is of full age under Iowa Code 599.1.
        # The model recognizes this only for a tax unit head or spouse.
        # For the parent exception, we cannot observe who applies. We
        # treat anyone with their own child in the household as applying.
        # This works for a teen applying for their baby, but counts wages
        # that should be excluded if the teen's parents apply for a
        # younger sibling.
        age = person("age", period.this_year)
        is_full_time_student = person("is_full_time_student", period.this_year)
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        is_parent = person("is_parent", period.this_year)
        parent_exception = p.count_minor_parent_earnings & is_parent
        excluded_minor = ~(is_head_or_spouse | parent_exception) & (
            (age <= p.minor_earnings_age)
            | ((age <= p.minor_student_age) & is_full_time_student)
        )
        wage_income = add(person, period, p.countable_income.earned_sources)
        # A net loss in self-employment income cannot offset other earned or
        # unearned income (IAC 441-170.2(1)"c"(1)), so the per-person
        # self-employment total is floored at zero.
        self_employment = add(
            person, period, p.countable_income.self_employment_sources
        )
        earned_per_person = wage_income + max_(self_employment, 0)
        counted_earned = spm_unit.sum(earned_per_person * ~excluded_minor)
        unearned_income = add(spm_unit, period, p.countable_income.unearned_sources)
        return counted_earned + unearned_income
