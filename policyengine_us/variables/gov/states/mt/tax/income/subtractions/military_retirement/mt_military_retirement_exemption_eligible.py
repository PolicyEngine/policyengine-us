from policyengine_us.model_api import *


def mt_military_exemption_eligible(person, period, parameters, start_date):
    """MCA 15-30-2120(9): residency and five-year tests for one payment stream."""
    resident = person("mt_military_retirement_exemption_residency_date", period)
    start = person(start_date, period)
    # Without a start date, the person is assumed to have lived in Montana
    # before the payments began.
    start_unknown = start == np.datetime64(date.min)
    year = period.start.year

    def qualifies(tax_year):
        # Whether the person has met (9)(a) by the end of the tax year. Once
        # met, it stays met while the person remains a resident.
        p = parameters(
            f"{tax_year}-01-01"
        ).gov.states.mt.tax.income.subtractions.military_retirement
        year_end = np.datetime64(f"{tax_year}-12-31")
        cutoff = np.datetime64("2023-06-30")
        new_resident = (resident > cutoff) | (
            p.june_30_2023_movers_qualify & (resident == cutoff)
        )
        resident_before_payments = (resident < start) | start_unknown
        return (
            p.in_effect
            & (resident <= year_end)
            & (start <= year_end)
            & (new_resident | resident_before_payments)
        )

    p = parameters(period).gov.states.mt.tax.income.subtractions.military_retirement
    # The window covers the first qualifying year and the four after it.
    in_window = qualifies(year)
    last_expired_year = year - p.eligibility_years
    # Parameters start in 2015, before anyone could qualify.
    if last_expired_year >= 2015:
        in_window = in_window & ~qualifies(int(last_expired_year))
    left_year = person("mt_military_retirement_exemption_nonresident_year", period)
    left = (left_year > 0) & (year >= left_year)
    return p.in_effect & in_window & ~left


class mt_military_retirement_exemption_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Military retirement pay meets Montana's residency and five-year tests"
    definition_period = YEAR
    documentation = (
        "Without mt_military_retirement_start_date, this is true for five "
        "years from 2024, or from the year of a later move to Montana. That "
        "overstates the exemption for a person who lived in Montana before "
        "July 2023 but received the pay before moving there. From 2029 it "
        "can understate the exemption for pay beginning after 2024 while "
        "the person is still within the five eligible years. "
        "Eligibility ends after a departure reported in "
        "mt_military_retirement_exemption_nonresident_year."
    )
    reference = (
        "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://archive.legmt.gov/content/Sessions/69th/Contractor_index/CH0586.pdf#page=6",
        "https://revenue.mt.gov/files/Forms/Montana-Working-Military-Retirement-and-Survivor-Benefit-Exemption.pdf#page=2",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        return mt_military_exemption_eligible(
            person, period, parameters, "mt_military_retirement_start_date"
        )
