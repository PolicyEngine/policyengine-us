from policyengine_us.model_api import *


class ky_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Kentucky CCAP countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.KY
    reference = "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=7"

    def formula(spm_unit, period, parameters):
        # Section 8(2): gross income received or anticipated by the applicant
        # and responsible adult, from the counted sources (Section 8(2), (4)).
        p = parameters(period).gov.states.ky.dcbs.ccap.income.countable_income
        person = spm_unit.members
        reported_role = person("ky_ccap_is_applicant_or_responsible_adult", period)
        year = period.this_year
        tax_role = person("is_tax_unit_head_or_spouse", year)
        has_eligible_child = person.spm_unit.any(
            person("ky_ccap_eligible_child", period)
        )
        # A parent applying for a child can be a tax dependent.
        possible_applicant = has_eligible_child & (
            person("is_adult", year) | person("is_parent", year)
        )
        counts_income = where(
            reported_role == -1, tax_role | possible_applicant, reported_role == 1
        )
        gross = add(person, period, p.sources)
        # Section 8(5)(a): deduct actual, legally obligated child support paid
        # to a party not living in the family's residence. Section 8(5)(b)'s
        # self-employment operating-cost deduction is inherent in
        # self_employment_income, which is already net of expenses.
        child_support = add(person, period, ["child_support_expense"])
        net_income = spm_unit.sum(where(counts_income, gross - child_support, 0))
        return max_(0, net_income)
