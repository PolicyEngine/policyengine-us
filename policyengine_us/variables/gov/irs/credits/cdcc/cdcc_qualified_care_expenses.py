from policyengine_us.model_api import *


class cdcc_qualified_care_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "Qualified care expenses before dependent care benefits"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s21/#b-2",
        "https://www.law.cornell.edu/cfr/text/26/1.21-1",
        "https://uscode.house.gov/us/usc/t26/s129/#e-1",
        "https://www.irs.gov/pub/irs-prior/f2441--2017.pdf#page=2",
        "https://www.irs.gov/pub/irs-prior/f2441--2025.pdf#page=2",
    )

    def formula(tax_unit, period, parameters):
        # A qualifying child cannot make an absent adult's care qualify.
        # Keep pooled adult costs when another adult could qualify.
        person = tax_unit.members
        adult = ~person("is_child", period) & person(
            "is_incapable_of_self_care", period
        )
        eligible = person("is_cdcc_eligible", period)
        candidate = person("is_tax_unit_dependent", period) | (
            person("is_tax_unit_head_or_spouse", period)
            & person.tax_unit("tax_unit_married", period)
        )
        excluded = tax_unit.any(adult & candidate & ~eligible) & ~tax_unit.any(
            adult & eligible
        )
        expenses = tax_unit("cdcc_qualifying_childcare_expenses", period) + where(
            excluded, 0, tax_unit.sum(person("care_expenses", period))
        )
        # 26 CFR 1.21-1(d)(5): after-school care of a pupil can be care of a
        # qualifying individual. It has a bill of its own, which
        # childcare_expenses leaves out. 1.21-1(f): a reimbursed part doesn't
        # count.
        person = tax_unit.members
        after_school = max_(person("after_school_expenses", period), 0)
        if np.any(after_school > 0):
            qualifying = tax_unit.sum(after_school * person("is_cdcc_eligible", period))
            share_paid = tax_unit.spm_unit("after_school_share_paid_by_family", period)
            expenses = expenses + qualifying * share_paid
        has_qualifying_individual = tax_unit("count_cdcc_eligible", period) > 0
        return where(has_qualifying_individual, max_(expenses, 0), 0)
