from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import (
    earnings_and_profit,
    reported_values,
    unit_values,
)


class wi_works_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Wisconsin Works countable income"
    unit = USD
    documentation = (
        "Counts income of the modeled W-2 group and disregards dependent "
        "children's earnings and SSI. Positive farm, partnership and S "
        "corporation income approximates gross receipts under W-2 Manual "
        "3.2.7.4 (PDF page 135)."
    )
    definition_period = MONTH
    reference = (
        "https://docs.legis.wisconsin.gov/document/statutes/49.141(1)(c)",
        "https://docs.legis.wisconsin.gov/document/statutes/49.145(3)(b)1.",
        # PDF pages 134-135, 138-139 (section 3.2.7.4 on page 135)
        "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/assets/pdf/W2ManualRelease2602.pdf#page=134",
    )
    defined_for = StateCode.WI

    def formula(spm_unit, period, parameters):
        earned = spm_unit.sum(spm_unit.members("tanf_gross_earned_income", period))
        unearned = spm_unit.sum(spm_unit.members("tanf_gross_unearned_income", period))
        support = spm_unit.sum(spm_unit.members("child_support_received", period))
        return earned + unearned - support

    def formula_2011_01_01(spm_unit, period, parameters):
        return unit_income(spm_unit, period, parameters, use_input=False)


def unit_income(spm_unit, period, parameters, *, use_input=True):
    if period.start.year < 2011:
        return spm_unit("wi_works_countable_income", period)

    def calculate():
        person = spm_unit.members
        year = period.this_year
        member = person("wi_works_group_member", year)
        dependent_child = person("wi_works_dependent_child", year)

        earnings, profit = earnings_and_profit(person, period, parameters)
        ssi = person("ssi", period)
        adult = person("is_adult", year)
        unearned = person("tanf_gross_unearned_income", period)
        # The federal TANF unearned-income total includes regular child support.
        child_support = person("child_support_received", period)

        # Recover annual cents before combining the monthly amounts.
        def annual_cents(amount):
            return np.round(amount.astype(np.float64) * MONTHS_IN_YEAR * 100)

        cents = (
            where(~dependent_child, annual_cents(earnings), 0)
            + where(~dependent_child, annual_cents(profit), 0)
            + where(adult & ~dependent_child, annual_cents(ssi), 0)
            + annual_cents(unearned)
            - annual_cents(child_support)
        )
        group = spm_unit.sum(where(member, cents, 0)) / (100 * MONTHS_IN_YEAR)
        # For an unknown group preserve the entered monthly vector only
        # within the reporting unit. Other units still need restored wages.
        name = "tanf_gross_earned_income"
        reported = np.not_equal(reported_values(person, name, period), None)
        whole_earnings = where(
            spm_unit.any(reported),
            spm_unit.sum(person(name, period)),
            spm_unit.sum(earnings),
        )
        whole_unit = (
            whole_earnings + spm_unit.sum(unearned) - spm_unit.sum(child_support)
        )
        return where(spm_unit("wi_works_group_is_known", year), group, whole_unit)

    if use_input:
        return unit_values(spm_unit, "wi_works_countable_income", period, calculate)
    return calculate()
