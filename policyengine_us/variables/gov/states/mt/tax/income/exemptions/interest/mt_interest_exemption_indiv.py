from policyengine_us.model_api import *


class mt_interest_exemption_indiv(Variable):
    value_type = float
    entity = Person
    label = "Montana interest exemption for separate filing"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2022_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=25",
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2023_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=28",
        # ARM 42.15.215: exempt U.S. government interest excluded on Line 2
        # cannot be excluded a second time under the senior interest exemption.
        "https://sosmt.gov/wp-content/uploads/wpfd/preview_files/Issue-03%2889cf4fdd289e311626a6758aa0046760%29.pdf#page=22",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        # On a separate return, only a filer aged 65+ qualifies, and only for
        # their own non-Treasury taxable interest up to the separate-column cap.
        p = parameters(period).gov.states.mt.tax.income.exemptions
        if p.applies:
            head_or_spouse = person("is_tax_unit_head_or_spouse", period)
            eligible = head_or_spouse & (
                person("age", period) >= p.interest.age_threshold
            )
            filing_status = person.tax_unit("filing_status", period)
            statuses = filing_status.possible_values
            cap = where(
                filing_status == statuses.JOINT,
                p.interest.cap.SEPARATE,
                p.interest.cap[filing_status],
            )
            # Exclude U.S. government interest already exempt on Line 2 (ARM 42.15.215).
            ordinary_interest = max_(
                person("taxable_interest_income", period)
                - person("us_govt_interest_person", period),
                0,
            )
            return where(eligible, min_(cap, ordinary_interest), 0)
        return 0
