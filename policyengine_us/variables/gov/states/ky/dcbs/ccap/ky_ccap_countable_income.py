from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ky.dcbs.ccap._family import (
    family_total,
)
from policyengine_us.variables.gov.usda.snap.income.snap_gross_self_employment_income_person import (
    partnership_profit,
)


class ky_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Kentucky CCAP countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/922/002/160/10239/",
        # PDF pages 7-8
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=7",
        # PDF pages 7-9
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=7",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=9",
    )

    # Preserve the earlier model before the August 2016 regulation.
    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ky.dcbs.ccap.income.countable_income
        gross = add(spm_unit, period, p.sources)
        child_support = add(spm_unit, period, ["child_support_expense"])
        return max_(0, gross - child_support)

    def formula_2016_08_17(spm_unit, period, parameters):
        # 922 KAR 2:160 Section 7(2): count only the applicant and
        # responsible adult, retaining income where the role is uncertain.
        p = parameters(period).gov.states.ky.dcbs.ccap.income.countable_income
        person = spm_unit.members
        carer = person("ky_ccap_is_caretaker", period)
        uncertain = person("ky_ccap_may_be_caretaker", period)
        gross = add(person, period, p.sources)
        child_support = add(person, period, ["child_support_expense"])
        after_support = gross - child_support
        net = where(carer, after_support, where(uncertain, max_(0, after_support), 0))
        return max_(0, family_total(spm_unit, period, net))

    def formula_2019_05_31(spm_unit, period, parameters):
        # Section 8(2): gross income received or anticipated by the applicant
        # and responsible adult, from the counted sources (Section 8(2), (4)).
        p = parameters(period).gov.states.ky.dcbs.ccap.income.countable_income
        person = spm_unit.members
        # When no caregiver is known, an adult dependent's income counts too.
        carer = person("ky_ccap_is_caretaker", period)
        uncertain = person("ky_ccap_may_be_caretaker", period)
        # Section 8(5)(b) counts the profit of every kind of business. The
        # regulation doesn't say that a loss lowers other income, so a loss
        # in this entry counts as zero.
        practice = max_(person("sstb_self_employment_income", period), 0)
        # Section 8(5)(b) covers a partner's profit too.
        gross = (
            add(person, period, p.sources)
            + practice
            + partnership_profit(person, period)
        )
        # Section 8(5)(a): deduct actual, legally obligated child support paid
        # to a party not living in the family's residence. Section 8(5)(b)'s
        # self-employment operating-cost deduction is inherent in
        # self_employment_income, which is already net of expenses.
        child_support = add(person, period, ["child_support_expense"])
        # MS 3565 allows support paid by each adult whose income counts.
        # A possible caretaker cannot offset another adult's income.
        after_support = gross - child_support
        net = where(carer, after_support, where(uncertain, max_(0, after_support), 0))
        return max_(0, family_total(spm_unit, period, net))
