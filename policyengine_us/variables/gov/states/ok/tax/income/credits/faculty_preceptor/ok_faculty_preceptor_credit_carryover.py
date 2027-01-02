from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


class ok_faculty_preceptor_credit_carryover(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma faculty preceptor credit carried over into this tax year"
    documentation = (
        "Enter previously awarded credit that remains unused and available to "
        "carry forward under 68 O.S. 2357.409(D), excluding expired balances. "
        "An entry, including zero, replaces the balance inferred from "
        "prior awards and reported Oklahoma tax."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.oscn.net/applications/OCISWeb/DeliverDocument.asp?CiteID=495803",
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/tax-credits/511-CR.pdf#page=1",
    )
    defined_for = StateCode.OK

    def calculate_output(simulation, variable_name, period):
        # Core carries no entry into a later year for inputs with an output hook.
        return simulation.calculate(variable_name, period)


class ok_faculty_preceptor_credit_available_carryover(Variable):
    value_type = float
    entity = TaxUnit
    label = "Available unused Oklahoma faculty preceptor credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.oscn.net/applications/OCISWeb/DeliverDocument.asp?CiteID=495803"
    )
    defined_for = StateCode.OK

    def formula_2027(tax_unit, period, parameters):
        balance = "ok_faculty_preceptor_credit_carryover"
        award = "ok_faculty_preceptor_credit_awarded"
        tax = "ok_income_tax_before_credits"
        entered = reported(tax_unit, balance, period)
        result = tax_unit(balance, period)
        if entered.all():
            return result

        # 68 O.S. 2357.409(D): five subsequent years. A missing tax
        # year cannot establish how much of the award was used.
        unused = np.zeros(tax_unit.count)
        for offset in range(min(5, period.start.year - 2026), 0, -1):
            year = period.offset(-offset)
            known = reported(tax_unit, tax, year)
            if not known.any():
                unused.fill(0)
                continue
            # An entered balance has no vintage. Only through 2031
            # can even the earliest possible award (2026) still count.
            if year.start.year >= 2027 and reported(tax_unit, balance, year).any():
                prior = tax_unit(balance, year) if period.start.year <= 2031 else 0
                unused = where(reported(tax_unit, balance, year), prior, unused)
            unused = unused + tax_unit(award, year)
            if np.any(unused > 0):
                child_credit = tax_unit("ok_child_care_child_tax_credit", year)
                available_tax = max_(0, tax_unit(tax, year) - child_credit)
                unused = where(known, max_(0, unused - available_tax), 0)
        return where(entered, result, unused)
