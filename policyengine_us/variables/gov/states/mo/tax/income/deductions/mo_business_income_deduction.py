from policyengine_us.model_api import *


class mo_business_income_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Missouri business income deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2023.pdf#page=16",
        "https://revisor.mo.gov/main/OneSection.aspx?section=143.022",
    )
    defined_for = StateCode.MO

    def formula_2022(tax_unit, period, parameters):
        p = parameters(period).gov.states.mo.tax.income.deductions.business_income
        person = tax_unit.members
        # The head's and spouse's business income; a tax unit dependent's is
        # on the dependent's own return.
        filer = ~person("is_tax_unit_dependent", period)
        # MO-1040 line 17 starts with signed Schedule C, E and F amounts.
        # Schedule C already includes tips, before federal QBI adjustments.
        sources = [
            "self_employment_income",
            "sstb_self_employment_income",
            "partnership_s_corp_income",
            "rental_income",
            "farm_rent_income",
            "estate_income",
            "farm_operations_income",
        ]
        profit = add(person, period, sources)
        # Offsetting profits and losses still count as reported schedules.
        has_schedule = np.logical_or.reduce(
            [person(source, period) != 0 for source in sources]
        )
        fallback = add(
            person,
            period,
            [
                "qualified_business_income",
                "sstb_qualified_business_income",
                "qbi_tip_income_exclusion",
            ],
        )
        business_income = where(has_schedule, profit, fallback)
        return p.rate * tax_unit.sum(filer * max_(0, business_income))
