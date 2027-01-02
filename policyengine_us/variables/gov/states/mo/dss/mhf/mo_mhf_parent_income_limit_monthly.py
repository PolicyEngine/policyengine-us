from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class mo_mhf_parent_income_limit_monthly(Variable):
    value_type = float
    entity = Person
    label = "Missouri MHF parent income limit for the month"
    unit = "/1"
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.MO
    reference = (
        "https://dssmanuals.mo.gov/family-mo-healthnet-magi/1810-000-00/1810-020-00/1810-020-10/",
        "https://dssmanuals.mo.gov/family-mo-healthnet-magi/magi-appendix-a/",
        "https://www.law.cornell.edu/cfr/text/42/435.603#d_4",
    )
    documentation = (
        "Monthly limit as a share of the calendar year's federal poverty "
        "guideline. Before July 2021, the model adds 5% of the monthly "
        "guideline to the frozen MHF limit. It rounds the sum to cents, "
        "then up to a whole dollar. From April 2017 through March 2018, "
        "Missouri's table is $1 lower for some household sizes. The model "
        "uses the table's $386 for three people. Other sizes keep the "
        "calculated limit. Missouri updates the guideline every April 1. "
        "From 2016 through 2021, January through March use the "
        "previous year's guideline for the five-percent disregard. In 2014 and "
        "2015, every month uses the calendar year's guideline. The disregard "
        "moved to the adult expansion group in July 2021. Household composition "
        "remains annual."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mo.dss.mhf.income_limit
        year = period.this_year
        size = person("medicaid_household_size", year)
        capped_size = min_(size, p.max_household_size).astype(int)
        additional_people = max_(size - p.max_household_size, 0)

        monthly_limit = p.amount[capped_size] + additional_people * p.additional_person
        state_group = person.household("state_group_str", year)
        monthly_fpg = fpg(size, state_group, year, parameters) / MONTHS_IN_YEAR
        # Use the guideline in effect in Missouri for the disregard, but
        # retain the calendar-year guideline for the model's income ratio.
        disregard_fpg = (
            fpg(
                size,
                state_group,
                year,
                parameters,
                year_lag=p.disregard_fpg_year_lag,
            )
            / MONTHS_IN_YEAR
        )
        # Under 42 CFR 435.603(d)(4), Appendix A included the 5-point
        # disregard in the MHF Adult row before adult expansion, and in
        # the AEG row from July 2021.
        dollar_limit = np.ceil(
            np.round(monthly_limit + p.fpl_disregard * disregard_fpg, 2)
        )
        if p.three_person_table_limit:
            dollar_limit = where(size == 3, p.three_person_table_limit, dollar_limit)
        return dollar_limit / monthly_fpg
