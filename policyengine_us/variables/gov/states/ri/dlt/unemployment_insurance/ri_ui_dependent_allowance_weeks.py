from policyengine_us.model_api import *


class ri_ui_dependent_allowance_weeks(Variable):
    documentation = """
    Weeks carrying Rhode Island UI dependents' allowances.

    Only one claimant may take the allowance for a dependent in a week
    (§ 28-44-6(b)(5)), and no other claimant may take it for a week in which
    the claimant who first established a benefit year receives benefits
    (260-RICR-40-05-1 § 1.24(B)). The model assumes both spouses' benefit
    years start together and, as a convention, treats the head as the first
    claimant: the head receives the allowance in each of the head's payable
    weeks, and a claiming spouse receives it only in the spouse's payable
    weeks after the head's end, whether the head's benefits run out or the
    head's unemployment ends. A head who is not monetarily eligible, for
    example for failing the § 28-44-11(b)(2) test for a later benefit year, has
    no payable weeks, so a claiming spouse receives the allowance in all of the
    spouse's payable weeks. The custody and physical-possession tiebreak of
    § 28-44-6(b)(5) is not modeled.
    """

    value_type = float
    entity = Person
    label = "Rhode Island UI dependents' allowance weeks"
    unit = "week"
    definition_period = YEAR
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-6.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-11.htm",
        "https://rules.sos.ri.gov/Regulations/part/260-40-05-1",
    )
    defined_for = StateCode.RI

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        payable_weeks = person("ri_ui_payable_weeks", period)
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        head_payable_weeks = tax_unit.max(payable_weeks * head)
        return where(
            head,
            payable_weeks,
            where(spouse, max_(payable_weeks - head_payable_weeks, 0), 0),
        )
