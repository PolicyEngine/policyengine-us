from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.de.dhss.liheap.income.de_liheap_countable_income_person import (
    student_income_exempt,
)


class de_liheap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Delaware LIHEAP adjusted annual countable income"
    defined_for = StateCode.DE
    reference = "https://liheapch.acf.gov/docs/2026/state-plans/DE_Plan_2026.pdf#page=5"

    def formula(spm_unit, period, parameters):
        # Keep income of members excluded from qualified household size.
        # Annual flows approximate the application's assessment period.
        income = add(spm_unit, period, ["de_liheap_countable_income_person", "tanf"])
        # This existing annual tax estimate approximates payroll withholding;
        # it does not observe actual withheld tax. It already includes the DE
        # employee paid-leave contribution through employee_payroll_tax.
        person = spm_unit.members
        p = parameters(period).gov.states.de.dhss.liheap.income
        age = person("age", period)
        student_exempt = student_income_exempt(person, period, age, p)
        excluded_earner = (age < p.earned_income_min_age) | student_exempt
        payroll_tax = add(
            person,
            period,
            [
                "employee_social_security_tax",
                "employee_medicare_tax",
                "de_employee_state_payroll_tax",
            ],
        )
        # DE withholding is a Person estimate. Excluded members' remaining
        # countable income (child support, Social Security benefits) is not
        # taxed, so all of their estimated state tax is removed.
        excluded_state_tax = where(
            excluded_earner, max_(person("de_withheld_income_tax", period), 0), 0
        )
        name = "spm_unit_paycheck_withholdings"
        supplied = reported(spm_unit, name, period)
        paycheck = spm_unit(name, period)
        if np.any(supplied) and not np.all(supplied):
            # Core fills blanks with zero in mixed inputs. Restore the usual
            # annual estimate only for those units, keeping reported zeros.
            estimate = add(
                spm_unit,
                period,
                [
                    "employee_payroll_tax",
                    "state_withheld_income_tax",
                    "income_tax_before_credits",
                ],
            ) - add(spm_unit, period, ["excess_advance_ptc_repayment"])
            paycheck = where(supplied, paycheck, estimate)
        # Use the unearned source totals, including military survivor
        # annuities and IRA distributions, without adding their parts again.
        pay_sources = [
            "employment_income",
            "military_basic_pay",
            "pension_income",
            "military_retirement_income",
            "retirement_distributions",
        ]
        pay = np.sum(
            [max_(person(source, period), 0) for source in pay_sources],
            axis=0,
            dtype=np.float64,
        )
        net_profit = person("self_employment_income", period) + max_(
            person("sstb_self_employment_income", period), 0
        )
        if period.start.year >= 2021:
            net_profit = max_(net_profit, 0)
        counted_pay = spm_unit.sum(where(~excluded_earner, pay, 0))
        counted_profit = spm_unit.sum(where(~excluded_earner, max_(net_profit, 0), 0))
        for source in ["farm_operations_income", "farm_rent_income"]:
            counted_profit += spm_unit.sum(
                where(~excluded_earner, max_(person(source, period), 0), 0)
            )
        # Remove excluded members' identifiable taxes before applying the cap.
        withholding = max_(
            paycheck
            - spm_unit.sum(where(excluded_earner, payroll_tax, 0) + excluded_state_tax),
            0,
        )
        # An estimate can include tax on interest, so cap it at counted pay,
        # pensions and business profit. Manual 418.3 counts self-employment at
        # adjusted gross income. The estimated tax stands in for the half of
        # self-employment tax that this takes off.
        withholding = where(
            supplied, withholding, min_(withholding, counted_pay + counted_profit)
        )
        city_earnings = where(
            person.household("in_wilmington", period),
            person("employment_income", period) + net_profit,
            person("de_wilmington_nonresident_earnings", period),
        )
        city_rate = parameters(period).gov.local.de.wilmington.tax.income.rate
        city_tax = max_(
            add(spm_unit, period, ["de_wilmington_earned_income_tax"])
            - spm_unit.sum(where(excluded_earner, max_(city_earnings, 0), 0))
            * city_rate,
            0,
        )
        # Federal income tax and additional Medicare are TaxUnit aggregates
        # without a person allocation; retain that annual-estimate limitation.
        # TANF is a household amount with no person-level student allocation.
        return max_(income - withholding - city_tax, 0)
