from policyengine_us.model_api import *


class tx_tanf_part_a_earned_income_after_disregard_person(Variable):
    value_type = float
    entity = Person
    label = "Texas TANF Part A earned income after disregards"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Monthly earnings after the work expense and one-third disregard, "
        "assuming Part A applies. The component starts with the October 2015 "
        "handbook revision."
    )
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1420-types-deductions#A1425.2",
    )
    defined_for = StateCode.TX

    def formula_2015_10_01(person, period, parameters):
        p = parameters(period).gov.states.tx.tanf.income
        earnings = person("tx_tanf_gross_earned_income", period)
        # Core divides yearly earnings by 12 in single precision. Restore the
        # yearly cents only when they reproduce the monthly amount, and take
        # the deductions in double precision.
        yearly = np.round(earnings.astype(float) * MONTHS_IN_YEAR, 2)
        monthly = yearly.astype(earnings.dtype) / MONTHS_IN_YEAR
        earnings = where(monthly == earnings, yearly / MONTHS_IN_YEAR, earnings)
        after_work_expense = max_(earnings - p.deductions.work_expense, 0)
        return after_work_expense * (1 - p.disregards.part_a_applicant_fraction)
