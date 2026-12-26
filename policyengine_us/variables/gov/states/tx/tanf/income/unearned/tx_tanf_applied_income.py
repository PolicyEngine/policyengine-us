from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.tanf.income.earned.tx_tanf_gross_earned_income import (
    counted_income,
)


class tx_tanf_applied_income(Variable):
    value_type = float
    entity = Person
    label = "Texas TANF applied income of a parent disqualified by immigration status"
    unit = USD
    definition_period = MONTH
    reference = (
        # Subsection (b) for a parent, (d) for a stepparent and (e) for the parent of an
        # unmarried minor parent, which take off the same amounts, in force since
        # September 1, 2009.
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-409",
        # A-1362.1.
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1360-determining-countable-income-special-household-situations",
        "https://fhb.hhs.texas.gov/sites/default/files/documents/laws-regulations/forms/H1100/H1100.pdf#page=1",
    )
    defined_for = "tx_tanf_immigration_disqualified_parent"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep fractions of a cent through the income limit and the grant.
        self.dtype = np.float64

    def formula(person, period, parameters):
        p = parameters(period).gov.states.tx.tanf
        earned = counted_income(person, period, p.income.sources.earned)
        net_earned = max_(earned - p.income.deductions.work_expense, 0)
        # A-1326.2: ongoing child support is the children's own income.
        sources = [
            s for s in p.income.sources.unearned if s != "child_support_received"
        ]
        unearned = counted_income(person, period, sources)
        payments = counted_income(
            person, period, ["child_support_expense", "alimony_expense"]
        )

        # § 372.409(b)(4): the budgetary needs of the parent and of each member
        # the parent supports who is outside the certified group "for any reason
        # other than failing to meet" the citizenship rules, such as a child on SSI.
        in_group = add(
            person, period, ["tx_tanf_eligible_child", "tx_tanf_eligible_parent"]
        )
        eligible_status = person("is_citizen_or_legal_immigrant", period.this_year)
        supported = eligible_status & (in_group == 0)
        size = 1 + person.tax_unit.sum(supported)
        # A-1424.1: a spouse, or a child aged 19 or older, counts as an adult.
        is_adult = person("is_tax_unit_head_or_spouse", period) | (
            person("age_in_month", period) >= p.age_threshold.student_dependent
        )
        has_second_adult = person.tax_unit.any(supported & is_adult)
        needs = p.needs_standard.budgetary_needs
        needs_amount = where(
            has_second_adult,
            needs.caretaker_with_second_parent.calc(size),
            needs.caretaker_without_second_parent.calc(size),
        )
        return max_(net_earned + unearned - payments - needs_amount, 0)
