from policyengine_us.model_api import *


class ma_employee_paid_leave_contribution_rate(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts employee paid leave contribution rate"
    documentation = (
        "Annual effective rate of the Massachusetts Paid Family and Medical "
        "Leave contribution that the employer may withhold from wages: the "
        "employee share of the family leave rate plus the employee share of "
        "the medical leave rate (M.G.L. c. 175M s. 6(c)-(e)). Contributions "
        "began October 1, 2019. The annual rate averages all twelve monthly "
        "rates, including inactive months, assuming evenly earned wages."
    )
    definition_period = YEAR
    unit = "/1"
    defined_for = StateCode.MA
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXII/Chapter175M/Section6",
        "https://malegislature.gov/Laws/SessionLaws/Acts/2026/Chapter101",
        "https://web.archive.org/web/20190716144139/https://www.mass.gov/news/notice-to-massachusetts-employers-about-pfml-delay",
    )

    def formula(person, period, parameters):
        months = period.get_subperiods(MONTH)
        total = 0
        for month in months:
            p = parameters(month).gov.states.ma.tax.payroll.paid_leave
            total = total + (
                p.family_rate * p.family_employee_share
                + p.medical_rate * p.medical_employee_share
            )
        return total / len(months)
