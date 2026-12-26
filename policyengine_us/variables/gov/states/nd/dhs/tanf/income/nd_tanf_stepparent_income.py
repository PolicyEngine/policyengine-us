from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class nd_tanf_stepparent_income(Variable):
    value_type = float
    entity = Person
    label = "Stepparent income that counts for North Dakota TANF"
    documentation = (
        "What is left of a stepparent's income after the employment expense, the "
        "standard of need for the stepparent and their own dependents at home, and "
        "the child or spousal support that they pay. It counts as unearned income of "
        "the parent and children. The state also takes off health insurance "
        "premiums, child care that nobody else pays and support for tax dependents "
        "who live elsewhere. If a parent marries while the family gets TANF, it "
        "counts nothing for six months. The model does neither: enter what is left, "
        "or 0. An entry for one person sets everybody without an entry to 0, so "
        "enter it for each stepparent in the run."
    )
    unit = USD
    definition_period = MONTH
    defined_for = "nd_tanf_is_stepparent"
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_105_40_55.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_30_20.htm",
        # N.D.A.C. 75-02-01.2-44(5)(a) and -60, PDF pages 33, 41
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=33",
    )

    def formula(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.states.nd.dhs.tanf
        # The time-limited share of wages isn't for stepparents (400-19-105-25).
        wages = person("tanf_gross_earned_income", period)
        expense = p.income.deductions.standard_employment_expense
        earned = max_(wages - max_(wages * expense.rate, expense.minimum), 0)

        # None of the stepparent's own dependents is in the TANF household.
        dependents = linked_child_count(
            person, year, person("is_tax_unit_dependent", year)
        )
        size = min_(dependents, p.benefit.max_children).astype(int)
        own_needs = p.benefit.standard_of_need[np.ones_like(size)][size]

        # Support is the income of the child it is for. For a child who lives
        # elsewhere it is the income of the member who receives it
        # (400-19-55-20-15-02).
        support = person("nd_tanf_child_support_received", period)
        excluded = max_(person("nd_tanf_excluded_child_support", period), 0)
        counted_support = where(dependents > 0, 0, max_(max_(support, 0) - excluded, 0))
        unearned = person("nd_tanf_gross_unearned_income", period) - support

        paid = add(person, period, ["child_support_expense", "alimony_expense"])
        income = earned + unearned + counted_support - own_needs - max_(paid, 0)
        ssi = person("nd_tanf_receives_ssi", period)
        return where(ssi, 0, max_(income, 0))
