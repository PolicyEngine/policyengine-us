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
        "Monthly published dollar ceiling expressed as a share of the "
        "calendar year's federal poverty guideline. In January-March 2021, "
        "Appendix A still used the 2020 guideline for the five-percent disregard. "
        "The 2021 guideline took effect in April, and the disregard moved to "
        "the adult expansion group in July. Before 2021, the model retains its "
        "calendar-year guideline approximation. Household composition remains annual."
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
        disregard_fpg = monthly_fpg
        if p.disregard_fpg_year_lag:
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
        # the AEG row from July 2021. Retain the published dollar rounding.
        published_limit = np.ceil(
            np.round(monthly_limit + p.fpl_disregard * disregard_fpg, 2)
        )
        return published_limit / monthly_fpg
