from policyengine_us.model_api import *


class federal_scholarship_qualified_contributions_eligible(Variable):
    value_type = float
    entity = Person
    label = "Eligible qualified scholarship cash contributions on this tax return"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s25F/",
        # Proposed 1.25F-2(a)(2) treats joint filers as separate donors.
        "https://www.govinfo.gov/content/pkg/FR-2026-10-02/html/2026-20277.htm",
    )

    def formula_2027_01_01(person, period, parameters):
        if not parameters(period).gov.irs.credits.federal_scholarship.in_effect:
            return np.zeros(person.count)
        qualified = person("federal_scholarship_qualified_contributions", period)
        cash = person("resolved_charitable_cash_donations_50_pct", period)
        filing_status = person.tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        sole_filer = person.tax_unit.nb_persons() == 1
        filer = (
            sole_filer
            | person("is_tax_unit_head", period)
            | (joint & person("is_tax_unit_spouse", period))
        )
        return where(filer, min_(max_(qualified, 0), max_(cash, 0)), 0)
