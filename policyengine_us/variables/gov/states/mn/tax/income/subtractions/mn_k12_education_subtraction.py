from policyengine_us.model_api import *


class mn_k12_education_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota K-12 Education Expense Subtraction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0132#stat.290.0132.4",
        "https://www.revenue.state.mn.us/sites/default/files/2026-07/m1m-25.pdf#page=5",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.subtractions.k12_education
        person = tax_unit.members
        # Minn. Stat. 290.0132 subd. 4 caps the subtraction for each
        # qualifying child separately: the lower amount for a child in
        # kindergarten to grade 6 and the higher amount for a child in grades
        # 7 to 12. Each child's expenses are capped on their own, so one
        # child's unused cap does not carry to another.
        # Subd. 4(c) applies the definitions in 290.0674, subd. 1a, whose
        # paragraph (d) gives "qualifying child" its IRC 32(c)(3) meaning, as
        # in mn_k12_qualifying_children.
        qualifying = person("is_in_k12_school", period) & person(
            "is_eitc_qualifying_child", period
        )
        expenses = max_(
            person("mn_k12_education_subtraction_qualifying_expenses_person", period),
            0,
        )
        cap = where(
            person("mn_k12_education_subtraction_higher_cap_eligible", period),
            p.cap.higher,
            p.cap.lower,
        )
        child_expenses = where(qualifying, expenses, 0)
        child_caps = where(qualifying, cap, 0)
        recorded = tax_unit.sum(child_expenses)
        unit_total = max_(tax_unit("k12_tuition_and_fees", period), 0)
        # Subd. 4(a)(3) lowers the subtraction by "any amount used to claim the
        # credit under section 290.0674". The credit takes expenses first. It
        # uses the smaller of the expenses and its phased-out cap divided by
        # its rate, which is the credit itself divided by its rate. It uses none
        # of mn_k12_subtraction_only_expenses.
        credit = max_(tax_unit("mn_k12_education_credit", period), 0)
        credit_rate = parameters(
            period
        ).gov.states.mn.tax.income.credits.k12_education.expense_rate
        used = credit / credit_rate if credit_rate > 0 else 0
        left = max_(max_(unit_total, recorded) - used, 0)
        # Children's records can't count more than the credit leaves. Any
        # excess comes off each child in proportion to that child's expenses.
        # Records that already leave out the credit's expenses have no excess.
        kept_share = np.divide(
            min_(recorded, left),
            recorded,
            out=np.zeros_like(recorded),
            where=recorded > 0,
        )
        child_left = child_expenses * tax_unit.project(kept_share)
        per_child = tax_unit.sum(min_(child_left, child_caps))
        # A household may hold only the tax unit's total, which the K-12
        # credit also reads. That total can't be split by child, so it meets
        # the sum of the children's caps.
        pooled = min_(left, tax_unit.sum(child_caps))
        has_child_records = recorded > 0
        return where(has_child_records, per_child, pooled)
