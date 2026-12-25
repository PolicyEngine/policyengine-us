from policyengine_us.model_api import *


class adjusted_gross_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Adjusted gross income"
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s62/"

    def formula(tax_unit, period, parameters):
        # Respect gross income or taxable shares entered directly for this year.
        simulation = tax_unit.simulation
        if any(
            period
            in simulation.get_holder(name).get_input_periods(simulation.branch_name)
            for name in ("irs_gross_income", "taxable_social_security")
        ):
            gross_income = add(tax_unit, period, ["irs_gross_income"])
        else:
            # Mirror irs_gross_income before person totals and benefit shares
            # round to float32. Section 86 gives one amount for the return.
            person = tax_unit.members
            sources = parameters(period).gov.irs.gross_income.sources
            income = np.zeros(person.count, dtype=np.float64)
            for source in sources:
                if source != "taxable_social_security":
                    income += max_(0, add(person, period, [source]))
            income -= person("excluded_medicaid_waiver_payments", period)
            filer = ~person("is_tax_unit_dependent", period)
            gross_income = tax_unit.sum(filer * income)
            if "taxable_social_security" in sources:
                gross_income += max_(
                    0, tax_unit("tax_unit_taxable_social_security", period)
                )
        above_the_line_deductions = tax_unit("above_the_line_deductions", period)
        agi = gross_income - above_the_line_deductions
        if parameters(period).gov.contrib.ubi_center.basic_income.taxable:
            agi += add(tax_unit, period, ["filer_basic_income"])
        return agi
