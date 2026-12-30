from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period, reform_changed_variable
from policyengine_us.tools.geography.county_helpers import (
    county_has_state_suffix,
    county_str_by_fips,
)
from policyengine_us.variables.gov.states.wa.dor.property_tax_exemption.senior_disabled._claim_year_report import (
    claim_year_report,
)
from policyengine_us.variables.gov.states.wa.dor.property_tax_exemption.senior_disabled.income.wa_pte_tier import (
    property_tax_exemption_tier,
)
from policyengine_us.variables.gov.states.wa.dor.property_tax_exemption.senior_disabled.wa_pte_categorical_eligible import (
    qualifies_as_survivor,
    qualifies_by_disability,
)
from policyengine_us.variables.gov.states.wa.dor.property_tax_exemption.senior_disabled.wa_pte_eligible import (
    qualifying_filer,
)

# Facts the model infers, and the annual source of each. The claim is filed in
# the assessment year, and former RCW 84.36.381(3)(a)(i) tests disability
# retirement "at the time of filing". The veteran facts are read for that same
# year, when the claimant must hold the rating they claim under.
INFERRED_FROM = {
    "wa_pte_retired_due_to_disability": "social_security_disability",
    "wa_pte_receives_va_disability_compensation": "is_fully_disabled_service_connected_veteran",
    "wa_pte_va_total_disability_rating": "is_fully_disabled_service_connected_veteran",
    "is_veteran": "is_veteran",
}


def assessment_year_fact(person, name, period):
    """A fact as entered for the collection year, or else as the assessment
    year's benefits and ratings imply."""
    # Read the variable before testing for an input. The test calculates
    # nothing, so without this read a branch that enters the fact would keep a
    # tier its parent had already calculated.
    collection_year_value = person(name, period)
    source = INFERRED_FROM.get(name)
    simulation = person.simulation
    if source is None or has_input_for_period(simulation, name, period):
        return collection_year_value
    # A reform that changes how a fact is inferred replaces this inference.
    # is_veteran is its own source and describes the year it is read for, so a
    # reform to it applies as of the assessment year.
    if source != name and reform_changed_variable(
        simulation.tax_benefit_system, name, period
    ):
        return collection_year_value
    return person(source, period.last_year) > 0


class wa_pte_reported_tier(Variable):
    value_type = int
    entity = TaxUnit
    label = "Washington senior and disabled property tax exemption tier using reported assessment facts"
    documentation = (
        "Enter the preceding assessment year's facts under the collection year. "
        "Enter the reported income and the frozen valuation for every collection "
        "year: without both for that year, the calculated tier is 0. "
        "A tier entered here stands for the county assessor's own decision. Like "
        "any entered variable, it replaces the calculation, so it needs no income "
        "report, and age, ownership and county are not tested. The exemption still "
        "needs that year's frozen valuation. A tier counts only for the year it is "
        "entered for, and one entered for a span of years is not used. Entering it "
        "for one tax unit turns off the calculation for every tax unit in the same "
        "simulation that year, so enter it for all. "
        "Report the Washington county as household county_fips or as an explicit "
        "household county enum, entered for that collection year, when "
        "county_fips is blank. Enter "
        "wa_pte_retired_due_to_disability, is_veteran, "
        "wa_pte_receives_va_disability_compensation and "
        "wa_pte_va_total_disability_rating under the collection year to have them "
        "used as entered. One that is not entered for anyone in the simulation is "
        "inferred from the assessment year's social_security_disability, "
        "veterans_benefits or is_fully_disabled_service_connected_veteran, so "
        "report those under the year they apply to."
    )
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://lawfilesext.leg.wa.gov/biennium/2023-24/Htm/Bills/Session%20Laws/House/1355-S.SL.htm",
        "https://dor.wa.gov/sites/default/files/2023-08/Income_ThreshTY24-26.pdf",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.wa.dor.property_tax_exemption.senior_disabled
        if not p.reported_regular_exemption_in_effect:
            return 0

        person = tax_unit.members
        age = person("wa_pte_assessment_year_age", period)
        # The shared age parameter is expressed at the end of the collection year.
        senior = np.isfinite(age) & (age >= p.age_threshold - 1)
        survivor = qualifies_as_survivor(person, period, age, p.survivor_age_threshold)
        categorical = (
            senior
            | survivor
            | qualifies_by_disability(
                person, period, p.veteran, read=assessment_year_fact
            )
        )
        # Former RCW 84.36.381(2) asks who owns the residence, not who heads the
        # tax return, so an entered claimant replaces the default. By default a
        # sole member is the claimant regardless of federal role, and larger tax
        # units use the bill estimate's head or joint spouse rule.
        sole_member = person.tax_unit("tax_unit_size", period) == 1
        entered_claimant = person("wa_pte_claimant", period)
        claimant = where(
            person.tax_unit.any(entered_claimant),
            entered_claimant,
            sole_member | qualifying_filer(person, period),
        )
        has_qualifying_claimant = tax_unit.any(categorical & claimant)
        owner_occupant = tax_unit("wa_pte_owner_occupant", period)
        assessed_value = claim_year_report(
            tax_unit, "wa_pte_assessor_approved_value", period
        )
        income = claim_year_report(
            tax_unit, "wa_pte_reported_combined_disposable_income", period
        )
        # Only negative zero marks an omitted report. A loss or ordinary zero counts.
        has_reported_income = np.isfinite(income) & (
            (income != 0) | ~np.signbit(income)
        )

        fips = tax_unit.household("county_fips", period).astype(str)
        reported_county = (
            county_str_by_fips().reindex(fips, fill_value="UNKNOWN").to_numpy()
        )
        # Require a supplied enum because county can fall back to the first
        # county in the household's state. Read county before testing for the
        # input, for the reason given in assessment_year_fact.
        county_enum = tax_unit.household("county", period).decode_to_str()
        if has_input_for_period(tax_unit.simulation, "county", period):
            reported_county = where(fips != "", reported_county, county_enum)
        county_known = county_has_state_suffix(reported_county, "WA")
        in_wa = tax_unit.household("state_code_str", period) == "WA"
        tier = property_tax_exemption_tier(
            income, reported_county, p.income.thresholds, in_wa
        )
        has_approved_value = np.isfinite(assessed_value) & (assessed_value >= 0)
        valid_claim = (
            has_qualifying_claimant
            & owner_occupant
            & has_approved_value
            & has_reported_income
            & county_known
        )
        return where(valid_claim, tier, 0)
