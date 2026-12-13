from policyengine_us.model_api import *

MONTHS_IN_QUARTER = 3


class ny_mctmt_total_employer_tax(Variable):
    value_type = float
    entity = Person
    label = "Total New York Metropolitan Commuter Transportation Mobility Tax"
    documentation = (
        "Employer-level New York MCTMT liability from aggregate quarterly "
        "payroll expense inputs in Zone 1 and Zone 2. The quarterly payroll "
        "inputs are assumed constant throughout the year, with each quarter "
        "subject to its own rate schedule."
    )
    definition_period = YEAR
    unit = USD
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/801",
        "https://www.tax.ny.gov/bus/mctmt/emp.htm",
    )

    def formula(person, period, parameters):
        zone_1_quarterly_payroll = person(
            "employer_ny_mctmt_zone_1_quarterly_payroll_expense", period
        )
        zone_2_quarterly_payroll = person(
            "employer_ny_mctmt_zone_2_quarterly_payroll_expense", period
        )
        # Adding in float32 can round a taxable cent down to the threshold.
        district_quarterly_payroll = np.add(
            zone_1_quarterly_payroll, zone_2_quarterly_payroll, dtype=np.float64
        )
        # Tax Law § 801(a)(1) sets rates by calendar quarter, including a
        # schedule change on July 1, 2025.
        quarter_starts = period.get_subperiods(MONTH)[::MONTHS_IN_QUARTER]
        total_tax = 0
        for quarter_start in quarter_starts:
            p = parameters(quarter_start).gov.local.ny.mctd.tax.payroll
            if p.separate_zones_in_effect:
                zone_1_base = zone_1_quarterly_payroll
                zone_2_base = zone_2_quarterly_payroll
            else:
                # Before July 2023, total district payroll set a single rate.
                zone_1_base = zone_2_base = district_quarterly_payroll
            tax = (
                p.rates.zone_1.calc(zone_1_base, right=True) * zone_1_quarterly_payroll
                + p.rates.zone_2.calc(zone_2_base, right=True)
                * zone_2_quarterly_payroll
            )
            total_tax += where(district_quarterly_payroll > p.threshold, tax, 0)
        return total_tax
