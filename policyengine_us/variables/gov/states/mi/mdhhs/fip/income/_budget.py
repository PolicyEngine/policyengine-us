from policyengine_us.model_api import *


def worksheet_amount(amount, p):
    return where(p.drop_worksheet_cents, np.floor(max_(amount, 0)), amount)


def countable_gross_earned_income(person, period, p):
    year = period.this_year
    is_child = person("is_child", year)
    attends_school = person("is_in_k12_school", year)
    # A co-resident adult represents someone providing care or supervision.
    has_caregiver = person.household.any(~is_child)
    exempt = p.disregard_student_earnings & is_child & attends_school & has_caregiver
    gross_earned = person("tanf_gross_earned_income", period)
    return worksheet_amount(where(exempt, 0, gross_earned), p)


def countable_unearned_income(spm_unit, period, p):
    # Treat undifferentiated child support as court-ordered direct support.
    sources = getattr(p, "unearned_sources", ["tanf_gross_unearned_income"])
    gross_unearned = spm_unit.sum(add(spm_unit.members, period, sources))
    return worksheet_amount(gross_unearned, p)
