from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.credits.cdcc.cdcc_limit import (
    credit_exclusion,
)
from policyengine_us.variables.gov.irs.income.adjusted_earnings import (
    adjusted_earnings_before_floor,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    tax_unit_parent_indices,
)


class mn_cdcc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota child and dependent care expense credit"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Starting in 2026, the phaseout reduces the calculated credit. "
        "Through 2025, the phaseout reduced a fixed cap determined by the number "
        "of qualifying individuals."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/2015/cite/290.067#stat.290.067.2",
        "https://www.revisor.mn.gov/statutes/2017/cite/290.067#stat.290.067.1",
        "https://www.revisor.mn.gov/statutes/2022/cite/290.067#stat.290.067.1",
        "https://www.revisor.mn.gov/statutes/2023/cite/290.067#stat.290.067.1",
        "https://www.irs.gov/pub/irs-prior/i2441--2018.pdf#page=4",
        "https://www.revisor.mn.gov/laws/2017/1/1/",
        # 2018 Schedule M1CD, Worksheet for Child Born in 2018
        "https://www.revenue.state.mn.us/sites/default/files/2018-11/m1cd_18.pdf#page=2",
        "https://www.revenue.state.mn.us/sites/default/files/2018-11/m1cd_18.pdf#page=3",
        "https://www.revenue.state.mn.us/sites/default/files/2019-12/m1cd_19.pdf#page=3",
        "https://www.revenue.state.mn.us/sites/default/files/2023-01/m1cd_20.pdf#page=3",
        "https://www.revenue.state.mn.us/sites/default/files/2023-02/m1cd_21.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2023-01/m1cd_22_0.pdf",
        "https://www.revisor.mn.gov/statutes/cite/290.067#stat.290.067.1",
        "https://www.revisor.mn.gov/statutes/cite/290.067#stat.290.067.1a",
        "https://www.law.cornell.edu/uscode/text/26/21#c",
        # 2025 and 2026 Schedule M1CD, lines 1-9, and Part 4 (lines 28-32) for
        # dependent care benefits. PDF pages 1-2 of each
        "https://www.revenue.state.mn.us/sites/default/files/2026-07/m1cd-25.pdf#page=1",
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1cd-26.pdf#page=1",
    )
    defined_for = "mn_cdcc_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.credits.cdcc
        dep_count = tax_unit("mn_cdcc_dependent_count", period)
        # Minn. Stat. §290.067 takes employment-related expenses from IRC
        # §21(b)(2): childcare plus care for a disabled adult qualifying
        # individual (care_expenses), for a unit with a qualifying individual.
        expenses = tax_unit("cdcc_qualified_care_expenses", period)
        # Dependent care benefits excluded under IRC §129 reduce the dollar
        # limit, and expenses paid with them do not count: IRC §21(c) through
        # 2025 (subd. 1(a) computed the credit under IRC §21) and subd. 1a(c)
        # from 2026. Schedule M1CD, Part 4, lines 28-32.
        excluded_benefits = credit_exclusion(tax_unit, period, parameters)
        remaining_expenses = max_(expenses - excluded_benefits, 0)
        # ... cap expense by number of qualifying dependents
        eligible_count = min_(dep_count, p.maximum_dependents)
        expense_limit = max_(
            p.maximum_expense * eligible_count - excluded_benefits,
            0,
        )
        maximum_eligible_expenses = min_(remaining_expenses, expense_limit)
        # ... cap expense by lower earnings of head and spouse if present
        # Line 2
        capped_expenses = min_(
            maximum_eligible_expenses,
            tax_unit("cdcc_credit_earned_income_limit", period),
        )
        if 2015 <= period.start.year <= 2025:
            # Subd. 1(c) required a joint return through 2022. From 2023
            # mn_cdcc_eligible supplies the remaining filing restrictions.
            person = tax_unit.members
            # The child must be the couple's own, not a grandchild or another
            # person's child. Without parent ids, a newborn counts as theirs.
            filer = person("is_tax_unit_head_or_spouse", period)
            first, second = tax_unit_parent_indices(person, period)
            own_child = (
                ((first >= 0) & filer[first])
                | ((second >= 0) & filer[second])
                | ~has_parent_ids(person, period)
            )
            qualifying = person("is_cdcc_eligible", period)
            age = person("age", period)
            newborns = tax_unit.sum(qualifying & (age < 1) & own_child)
            filing_status = tax_unit("filing_status", period)
            joint = filing_status == filing_status.possible_values.JOINT
            assistance = tax_unit_non_dep_sum(
                "dependent_care_employer_benefits", tax_unit, period
            )
            # Form 2441 instructions, p. 4. Preserve business losses until
            # the newborn worksheet combines both filers' earnings.
            earnings = (
                adjusted_earnings_before_floor(person, period)
                + person("farm_operations_income", period)
                + person("partnership_self_employment_net_earnings", period)
            )
            combined_earnings = max_(tax_unit.sum(earnings * filer), 0)
            deemed_expenses = where(
                (joint | (period.start.year >= 2023)) & (assistance <= 0),
                min_(
                    p.maximum_expense * min_(newborns, p.maximum_dependents),
                    combined_earnings,
                ),
                0,
            )
            # M1CD steps 4a–4c. Only a child's own entry identifies care
            # distinct from the newborn's. Retain the ordinary limits on
            # out-of-pocket costs, including the effect of subsidies.
            charge = "pre_subsidy_childcare_expenses"
            older = qualifying & (age >= 1) & person("is_child", period)
            entered = reported(person, charge, period) & older
            older_costs = tax_unit.sum(person(charge, period) * entered)
            childcare = tax_unit("cdcc_qualifying_childcare_expenses", period)
            actual = min_(older_costs, min_(childcare, capped_expenses))
            capped_expenses = max_(
                capped_expenses, min_(expense_limit, deemed_expenses + actual)
            )
        # calculate pre-phaseout credit amount
        # Line 5
        agi = tax_unit("adjusted_gross_income", period)
        # Schedule M1CD Table 3 and Minn. Stat. §290.067, subd. 1b:
        # the percentage falls only when AGI exceeds a cutoff.
        pre_phaseout_amount = capped_expenses * p.expense_fraction.calc(agi, right=True)

        if p.phaseout_reduces_credit:
            # Minn. Stat. §290.067, subd. 1(a), effective in 2026.
            reduction = max_(0, agi - p.phaseout_threshold) * p.phaseout_rate
            return max_(0, pre_phaseout_amount - reduction)

        # Through 2025, excess AGI reduces the fixed cap on the credit.
        phaseout_amount = tax_unit("mn_cdcc_phase_out", period)
        smaller_of_expenses_and_reduced_credit = min_(
            pre_phaseout_amount, phaseout_amount
        )
        if period.start.year < 2017:
            # Subdivision 2 then limited the credit at every income.
            return smaller_of_expenses_and_reduced_credit
        return where(
            agi > p.phaseout_threshold,
            smaller_of_expenses_and_reduced_credit,
            pre_phaseout_amount,
        )
