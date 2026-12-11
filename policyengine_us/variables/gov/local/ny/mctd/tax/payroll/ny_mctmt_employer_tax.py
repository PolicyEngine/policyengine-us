from policyengine_us.model_api import *

MONTHS_IN_QUARTER = 3


class ny_mctmt_employer_tax(Variable):
    value_type = float
    entity = Person
    label = "New York Metropolitan Commuter Transportation Mobility Tax"
    documentation = (
        "Employer-side New York MCTMT liability attributable to this worker, "
        "using household county as a proxy for work location and employer "
        "quarterly payroll expense as a proxy for applicable zone brackets. "
        "Annual wages are assumed to accrue evenly across calendar quarters, "
        "each subject to the rate schedule in effect for that quarter."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/801",
        "https://www.tax.ny.gov/bus/mctmt/emp.htm",
    )

    def formula(person, period, parameters):
        quarter_payroll = person("ny_mctmt_employer_quarterly_payroll_expense", period)
        in_zone_1 = person.household("in_nyc", period)
        in_zone_2 = person.household("in_ny_mctd_zone_2", period)
        # Tax Law § 801(a)(1) sets rates by calendar quarter, including a
        # schedule change on July 1, 2025.
        quarter_starts = period.get_subperiods(MONTH)[::MONTHS_IN_QUARTER]
        rate_sum = 0
        for quarter_start in quarter_starts:
            p = parameters(quarter_start).gov.local.ny.mctd.tax.payroll.rates
            rate_sum += select(
                [in_zone_1, in_zone_2],
                [
                    p.zone_1.calc(quarter_payroll, right=True),
                    p.zone_2.calc(quarter_payroll, right=True),
                ],
                default=0,
            )

        return (
            rate_sum / len(quarter_starts) * person("payroll_tax_gross_wages", period)
        )
