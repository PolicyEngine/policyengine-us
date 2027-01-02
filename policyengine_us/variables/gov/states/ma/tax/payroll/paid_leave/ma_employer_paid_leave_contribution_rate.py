from policyengine_us.model_api import *


class employer_ma_paid_leave_covered_workers(Variable):
    value_type = int
    entity = Person
    label = "Employer count of Massachusetts PFML covered individuals"
    documentation = (
        "Under 458 CMR 2.05(2), use the average number of covered individuals "
        "across pay periods in the previous calendar year. "
        "Zero means none are covered. Use -1 when unknown to fall back to "
        "total employer headcount."
    )
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.MA
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXII/Chapter175M/Section6",
        "https://www.mass.gov/doc/458-cmr-2-family-and-medical-leave/download#page=12",
    )


class ma_employer_paid_leave_contribution_rate(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts employer paid leave contribution rate"
    documentation = (
        "Annual effective rate of the employer's share of the Massachusetts "
        "Paid Family and Medical Leave contribution: the parts of the family "
        "and medical leave rates the employer may not deduct from wages, for "
        "employers with at least 25 covered individuals. The annual rate "
        "averages all twelve monthly rates and applies each monthly threshold. "
        "It excludes any employee share paid voluntarily by the employer."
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
        reported = person("employer_ma_paid_leave_covered_workers", period)
        covered = where(reported == -1, person("employer_headcount", period), reported)
        months = period.get_subperiods(MONTH)
        total = 0
        for month in months:
            p = parameters(month).gov.states.ma.tax.payroll.paid_leave
            rate = p.family_rate * (1 - p.family_employee_share) + p.medical_rate * (
                1 - p.medical_employee_share
            )
            liable = covered >= p.employer_headcount_threshold
            total = total + where(liable, rate, 0)
        return total / len(months)
