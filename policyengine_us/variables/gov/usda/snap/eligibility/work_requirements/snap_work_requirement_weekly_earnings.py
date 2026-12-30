from policyengine_us.model_api import *


def weeks_averaged(person, year, parameters):
    """The weeks that a year's earnings are divided by."""
    if parameters(year).gov.simulation.snap_work_tests_average_over_year:
        return WEEKS_IN_YEAR
    weeks = person("weeks_worked", year)
    return where(weeks > 0, min_(weeks, WEEKS_IN_YEAR), WEEKS_IN_YEAR)


class snap_work_requirement_weekly_earnings(Variable):
    value_type = float
    entity = Person
    label = "Weekly earnings for the SNAP 30-hour work registration exemption"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Weekly earnings from employment and self-employment, including "
        "farming, compared with the federal minimum wage times 30 hours in the "
        "earnings-equivalent prong of the 30-hour work registration "
        "exemption (7 U.S.C. 2015(d)(2)(E); 7 CFR 273.7(b)(1)(vii)). Annual "
        "earnings are averaged over all 52 weeks, the same denominator "
        "snap_work_requirement_weekly_hours uses: earnings per week worked "
        "would restore the exemption for every part-year worker whose usual "
        "hours are 30 or more at a wage of at least the minimum. With "
        "gov.simulation.snap_work_tests_average_over_year set to false, "
        "earnings are divided by weeks worked instead (52 when weeks worked "
        "are not reported). Before-labor-supply-response inputs avoid a "
        "SNAP to labor supply to SNAP cycle, and self-employment losses are "
        "floored at zero as in snap_gross_self_employment_income_person. Farm "
        "earnings are the person's own SNAP farm profit "
        "(snap_counted_farm_profit), before another member's farm loss, so a "
        "figure entered as snap_farm_operations_income counts here. "
        "Known limitation: under annual averaging, a part-year worker whose "
        "annual earnings reach the federal minimum wage x 30 hours x 52 "
        "weeks ($11,310 at $7.25 an hour) is exempt in every month of the "
        "year. For farm profit, is_snap_work_registration_exempt_employed puts "
        "the month's own amount in place of this average."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2015/#d-2",
        "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(b)(1)(vii)",
    )

    def formula(person, period, parameters):
        sources = [
            max_(person("employment_income_before_lsr", period), 0),
            max_(person("self_employment_income_before_lsr", period), 0),
            max_(person("sstb_self_employment_income_before_lsr", period), 0),
            add(person, period, ["snap_counted_farm_profit"]),
        ]
        # Add in double precision and round to the cent, so that twelve months of
        # farm profit stored in single precision don't put a person who earns the
        # threshold exactly a hair below it.
        earnings = np.round(sum(source.astype(np.float64) for source in sources), 2)
        return earnings / weeks_averaged(person, period, parameters)
