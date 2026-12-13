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
        "each subject to the rate schedule in effect for that quarter. The "
        "employer's district payroll is the larger of that proxy and any "
        "payroll entered for the two zones."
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
        zone_inputs = add(
            person,
            period,
            [
                "employer_ny_mctmt_zone_1_quarterly_payroll_expense",
                "employer_ny_mctmt_zone_2_quarterly_payroll_expense",
            ],
        )
        # The threshold applies to payroll across the whole district.
        district_payroll = max_(quarter_payroll, zone_inputs)
        # Tax Law § 801(a)(1) sets rates by calendar quarter, including a
        # schedule change on July 1, 2025.
        quarter_starts = period.get_subperiods(MONTH)[::MONTHS_IN_QUARTER]
        rate_sum = 0
        for quarter_start in quarter_starts:
            p = parameters(quarter_start).gov.local.ny.mctd.tax.payroll
            # Before July 2023, total district payroll set a single rate.
            base = quarter_payroll if p.separate_zones_in_effect else district_payroll
            rate_sum += select(
                [district_payroll <= p.threshold, in_zone_1, in_zone_2],
                [
                    0,
                    p.rates.zone_1.calc(base, right=True),
                    p.rates.zone_2.calc(base, right=True),
                ],
                default=0,
            )

        return (
            rate_sum / len(quarter_starts) * person("payroll_tax_gross_wages", period)
        )
