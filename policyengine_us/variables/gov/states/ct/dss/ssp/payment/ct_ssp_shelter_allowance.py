from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class ct_ssp_shelter_allowance(Variable):
    value_type = float
    entity = Person
    label = "Connecticut SSP shelter allowance"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CT
    reference = (
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm4--treatment-of-assets-standards-and-assistance/4520_15.doc?rev=f8ceadf9f42c442dba1683b42b5bbfbc",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/policy-transmittals/2011/11-10.pdf?rev=1aa0c1d4ff4f40498f4efed2e8bb5d22#page=6",
        "https://portal.ct.gov/-/media/Departments-and-Agencies/DSS/Fact-Sheets-and-Issue-Briefs/Fact-Sheets/AgedBlindDiabledFactSheet.pdf#page=2",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/fact-sheets-and-issue-briefs/fact-sheets/dss-program-standards-chart-effective-010126.pdf#page=1",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ct.html",
    )

    def formula(person, period, parameters):
        # Boarding home shelter is understated: real need uses the
        # facility's per diem rate (committee-set, varies by facility),
        # not the $0 in the parameter table.  Modeling the facility
        # rate requires a per-facility input variable.
        p = parameters(period).gov.states.ct.dss.ssp
        arrangement = person("ct_ssp_living_arrangement", period)
        rent = person("rent", period)
        year = period.this_year
        mortgage = person.spm_unit("mortgage_payments", year)
        adults = person.spm_unit("spm_unit_count_adults", year)
        # Allocate the unit's monthly mortgage equally among its adults.
        mortgage_share = where(
            person("is_adult", year),
            mortgage / (MONTHS_IN_YEAR * max_(adults, 1)),
            0,
        )

        shelter_cost = rent + mortgage_share
        cohabiting_spouse = _ssi_spouse_index(person, year) >= 0
        married_cap = p.married_mortgage_shelter_cap
        # Apply the shared shelter cap to spouses when counting a mortgage.
        shelter_cost = where(
            cohabiting_spouse & (mortgage_share > 0),
            where(married_cap > 0, min_(shelter_cost, married_cap), rent),
            shelter_cost,
        )
        max_allowance = p.shelter_allowance[arrangement]
        return min_(shelter_cost, max_allowance)
